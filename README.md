
# Empiricus

## Descrição do Projeto

O sistema permite:

-   **Receber pedidos de entrega**  via API REST.
-   **Processar pedidos assincronamente**, simulando o fluxo de entrega com delays realistas.
-   **Emitir eventos**  a cada mudança de status (ex: "Pedido Recebido", "Em Separação", "Em Transporte", "Entregue").
-   **Persistir dados**  dos pedidos e eventos em banco de dados relacional.
-   **Consultar histórico de eventos**  e status atual via APIs.

Ele garante  **consistência total**  (nenhum evento perdido, mesmo em falhas) e  **baixa latência**  no processamento, utilizando arquitetura orientada a eventos com outbox pattern e fila de mensagens.

## Arquitetura

O sistema segue uma  **arquitetura orientada a eventos, desacoplada e escalável**, composta por:

-   **API (FastAPI)**: Recebe requisições REST para criação e consulta de pedidos. Persiste pedidos e eventos iniciais no banco de dados.
-   **Publisher (Outbox Publisher)**: Lê eventos da tabela  `outbox_events`  (outbox pattern) e publica na fila RabbitMQ com confirmações de entrega.
-   **Worker (Order Worker)**: Consome mensagens da fila, avança o status do pedido sequencialmente (pipeline: RECEIVED → PICKING → IN_TRANSIT → DELIVERED) e emite novos eventos. Usa idempotência para evitar reprocessamento.
-   **Banco de Dados (PostgreSQL)**: Armazena pedidos, eventos e mensagens processadas. Usa transações para consistência.
-   **Fila (RabbitMQ)**: Desacopla API/Publisher do Worker, permitindo escalabilidade (múltiplos workers) e resiliência (DLQ para mensagens falhidas).

### Fluxo de Dados

1.  Usuário cria pedido via API → Persistido no DB + evento inicial na outbox.
2.  Publisher lê outbox e publica na fila.
3.  Worker consome, avança status, gera novos eventos/outbox.
4.  Ciclo se repete até "DELIVERED" (com delays de 2s para simulação).

### Estratégias para Consistência e Baixa Latência

-   **Consistência Total**:
    -   **Outbox Pattern**: Eventos são salvos no DB (tabela  `outbox_events`) antes de publicar na fila. Publisher confirma publicação e marca como "published". Evita perdas em falhas (requisito: "nenhum evento ou estado pode ser perdido").
    -   **Idempotência**: Tabela  `processed_messages`  rastreia mensagens processadas (via  `message_id`  ou hash MD5 como fallback). Worker ignora duplicatas, prevenindo reprocessamento.
    -   **Transações DB**: Commits atômicos garantem integridade. DLQ (Dead Letter Queue) para mensagens falhidas, permitindo análise/debug.
-   **Baixa Latência**:
    -   **Batching no Publisher**: Processa até 10 eventos por ciclo (limit=10), reduzindo overhead.
    -   **Processamento Assíncrono**: Worker consome mensagens em tempo real, com prefetch=1 para balanceamento de carga.
    -   **Retries e Backoff**: Conexões com RabbitMQ/DB têm retry exponencial (até 30s), evitando travamentos.
    -   **Simulação Realista**: Delays de 2s entre avanços de status, mas processamento interno é rápido (<1s por mensagem).

O sistema é  **resiliente a falhas**: Recupera automaticamente após reinícios (dados persistem via volumes Docker). Logs estruturados (INFO/ERROR) facilitam monitoramento.


## Tecnologias Utilizadas

| Tecnologia  | Justificativa |
|-------------|----------------|
| **FastAPI** | Framework REST rápido e moderno para APIs. Escolhido por validação automática com Pydantic, documentação OpenAPI integrada e alta performance assíncrona. Ideal para endpoints simples e escaláveis. |
| **SQLAlchemy** | ORM para persistência relacional. Suporte a transações, relacionamentos (ex: Order ↔ OrderEvent) e compatibilidade com PostgreSQL. Sessions e commits garantem consistência. |
| **PostgreSQL** | Banco de dados relacional robusto com propriedades ACID, suporte a JSON para payloads e boa escalabilidade. Usado para persistir pedidos e eventos com índices para queries eficientes. |
| **RabbitMQ** | Fila de mensagens usada para arquitetura event-driven. Garante desacoplamento entre serviços, confiabilidade via DLQ/ack/retry e escalabilidade com múltiplos consumidores. |
| **Pika** | Cliente Python para RabbitMQ. Permite conexões bloqueantes simples, suporte a heartbeats e confirmações de entrega. |
| **Docker & Docker Compose** | Containerização para isolar ambiente, rodar todos os serviços localmente e simular produção. Docker Compose orquestra API, banco e filas com dependências e healthchecks. |


## Instalação e Execução

### Pré-requisitos

-   Docker e Docker Compose instalados.
-   Porta 8000 (API), 5432 (DB), 5672/15672 (RabbitMQ) livres.


### Passos para Executar Localmente

1.  **Clone o Repositório**:
    
    Copy code
    
    `git clone <url-do-repo>` 
    `cd <pasta-do-projeto>`
    
2.  **Execute com Docker Compose**:
    `docker-compose up --build`
    
    -   Isso inicia: API (porta 8000), DB (PostgreSQL), RabbitMQ (porta 5672/15672) e serviços auxiliares (publisher, worker).
    -   Aguarde healthchecks (DB/RabbitMQ prontos em ~30s).
    -   Acesse a documentação da API: http://localhost:8000/docs (Swagger UI).
3.  **Verifique Status**:
    
    -   Healthcheck:  `curl GET http://localhost:8000/healthz`  →  `{"status": "ok"}`.
    -   RabbitMQ UI: http://localhost:15672 (user: guest, pass: guest).



## Uso da API

### Endpoints

-   **POST /orders/**: Cria um pedido.
    -   Corpo:  `{"description": "string"}`  (obrigatório, min 1 char).
    -   Header opcional:  `Idempotency-Key`  (para evitar duplicatas).
    -   Resposta:  `{"order_id": "uuid"}`.
-   **GET /orders/{order_id}**: Consulta status atual.
    -   Resposta:  `{"id": "uuid", "description": "string", "status": "DELIVERED", "created_at": "datetime", "updated_at": "datetime", "idempotency_key": null}`.
-   **GET /orders/{order_id}/events**: Consulta histórico de eventos.
    -   Resposta:  `[{"event_type": "RECEIVED", "created_at": "datetime"}, ...]`.

### Exemplos de Uso

1.  **Criar Pedido**:
    
    `curl -X  POST http://localhost:8000/orders/ \  -H  "Content-Type: application/json" \  -d '{"description": "Entrega de notebook"}'`
    
    -   Retorna:  `{"order_id": "b391eea7-5be0-4db4-aebc-eed00cf1788a"}`.
2.  **Consultar Status**  (aguarde ~8s para avanço completo):
    
    `curl GET http://localhost:8000/orders/b391eea7-5be0-4db4-aebc-eed00cf1788a`
    
    -   Inicial:  `"status": "RECEIVED"`.
    -   Após avanço:  `"status": "DELIVERED"`.
3.  **Consultar Eventos**:
    
    `curl GET http://localhost:8000/orders/b391eea7-5be0-4db4-aebc-eed00cf1788a/events`
    
    -   Retorna lista com 4 eventos (RECEIVED, PICKING, IN_TRANSIT, DELIVERED).

### Simulação do Fluxo

-   Após criação, o worker avança automaticamente o status a cada 2s.
-   Monitore logs:  `docker logs empiricus_worker`  (mostra processamento).
-   Em caso de falha, mensagens vão para DLQ (verifique RabbitMQ UI).



## Monitoramento e Logs

O sistema utiliza  **logs estruturados**  (via biblioteca  `logging`  em Python) para rastrear inicialização, processamento, erros e eventos, garantindo visibilidade em todo o fluxo. Combine com métricas básicas e UI do RabbitMQ para monitoramento completo. Todos os logs são acessíveis via Docker e persistem enquanto os containers estão ativos.

### Fontes de Logs por Serviço

Cada container gera logs específicos. Use os comandos abaixo para acessar. Adicione  `-f`  para seguir logs em tempo real (útil durante testes) e  `| grep "<termo>"`  para filtrar (ex: erros ou IDs específicos).

-   **API (`empiricus_api`)**: Logs de requisições REST, inicialização e erros de endpoint/DB.
    
    -   **Comandos**:
        -   `docker logs empiricus_api`  (histórico completo).
        -   `docker logs -f empiricus_api`  (tempo real).
        -   `docker logs empiricus_api | grep "POST"`  (filtrar criações de pedidos).
    -   **O que mostra**: Inicialização ("Application startup complete"), requisições ("POST /orders/ 201"), erros (ex: IntegrityError para campos obrigatórios) e métricas Prometheus.
    -   **Uso**: Debug de APIs (ex: validar criação de pedidos) e erros de persistência.
-   **Worker (`empiricus_worker`)**: Logs de consumo de mensagens, avanço de status e idempotência.
    
    -   **Comandos**:
        -   `docker logs empiricus_worker`  (histórico completo).
        -   `docker logs -f empiricus_worker`  (tempo real, ideal para ver processamento).
        -   `docker logs empiricus_worker | grep "advanced"`  (filtrar avanços de status).
        -   `docker logs empiricus_worker | grep "already processed"`  (verificar idempotência).
    -   **O que mostra**: Conexões RabbitMQ (retries em falhas), consumo ("Received message  <id>"), processamento ("Order  <id>  advanced to  <status>"), erros (ex: order não encontrado) e finalizações ("processed successfully").
    -   **Uso**: Principal para validar processamento assíncrono, fluxo de eventos e resiliência (retries).
-   **Publisher (`empiricus_publisher`)**: Logs de leitura da outbox e publicação na fila.
    
    -   **Comandos**:
        -   `docker logs empiricus_publisher`  (histórico completo).
        -   `docker logs -f empiricus_publisher`  (tempo real).
        -   `docker logs empiricus_publisher | grep "Published"`  (filtrar publicações bem-sucedidas).
        -   `docker logs empiricus_publisher | grep "error"`  (erros de publicação).
    -   **O que mostra**: Inicialização, conexões DB/RabbitMQ, publicações ("Published event  <id>"), lotes processados (até 10 eventos) e erros (ex: unroutable ou connection failure).
    -   **Uso**: Verificar consistência entre DB e fila (ex: eventos publicados sem perdas).
-   **Banco de Dados (`empiricus_db`)**: Logs de consultas SQL, transações e erros de integridade.
    
    -   **Comandos**:
        -   `docker logs empiricus_db`  (histórico completo).
        -   `docker logs -f empiricus_db`  (tempo real).
        -   `docker logs empiricus_db | grep "INSERT"`  (filtrar inserções de pedidos).
        -   `docker logs empiricus_db | grep "violates"`  (erros de constraint, ex: NULL em campos obrigatórios).
    -   **O que mostra**: Inicialização PostgreSQL ("database system is ready"), queries ("INSERT INTO orders"), erros (ex: "null value in column 'updated_at'") e conexões.
    -   **Uso**: Debug de persistência e transações (ex: validar consistência total).
-   **RabbitMQ (`empiricus_rabbit`)**: Logs de conexões, filas e mensagens.
    
    -   **Comandos**:
        -   `docker logs empiricus_rabbit`  (histórico completo).
        -   `docker logs -f empiricus_rabbit`  (tempo real).
        -   `docker logs empiricus_rabbit | grep "connection"`  (filtrar conexões abertas/fechadas).
        -   `docker logs empiricus_rabbit | grep "DLQ"`  (mensagens na Dead Letter Queue).
    -   **O que mostra**: Inicialização ("Server startup complete"), conexões ("accepting AMQP connection"), criação de filas/exchanges ("orders", DLX/DLQ) e erros (ex: "missed heartbeats" por inatividade).
    -   **Uso**: Monitorar fila de mensagens, DLQ e escalabilidade (ex: múltiplas conexões).


-   **Métricas Adicionais**: Acesse  `/metrics`  (Prometheus) para contadores de requests/errors da API.
-   **RabbitMQ UI**: Monitore filas ativas/DLQ em http://localhost:15672 (user: guest, pass: guest) – complementa logs para mensagens pendentes.