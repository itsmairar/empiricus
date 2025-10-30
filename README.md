
# Empiricus

Este projeto implementa um serviço de **gestão de pedidos** usando:
- **FastAPI** – API REST
- **PostgreSQL** – Banco relacional
- **RabbitMQ** – Integração assíncrona (eventos)
- **Worker Python** – Consome mensagens e processa eventos
- **Docker Compose** – Orquestração dos serviço

---

## Funcionalidades

Criar pedidos  
Consultar pedidos  
Registrar eventos de pedido (async)  
Worker escutando fila RabbitMQ  
Persistência em PostgreSQL  
Containers isolados via Docker

---
## Estratégias adotadas para garantir consistência e baixa latência

Para garantir que o sistema responda rapidamente ao cliente e processe os pedidos de forma confiável, foram adotadas as seguintes estratégias:

- **Processamento assíncrono com RabbitMQ**  
  Após a criação do pedido, a API publica uma mensagem na fila e responde imediatamente ao cliente, sem bloquear a requisição.

- **Worker dedicado para processamento**  
  Um worker Python consome os eventos da fila e executa o processamento de forma isolada.  
  Isso reduz carga na API e mantém baixa latência mesmo com alto volume.

- **Persistência em PostgreSQL**  
  Os pedidos são armazenados com consistência em banco relacional, permitindo consulta, histórico e auditoria.

- **Containerização dos serviços**  
  API, banco, RabbitMQ e worker rodam em containers separados via Docker Compose, garantindo isolamento, reprodutibilidade e facilidade de escala.

---
## Como executar

### Pré-requisitos
- Docker Desktop instalado
- Porta 8000 e 5432 livres no host
```
cd empiricus
docker compose up -d --build
```

## Acessos úteis

| Serviço       | URL                          | Usuário/Senha   |
|---------------|------------------------------|-----------------|
| API Docs      | http://localhost:8000/docs   | —               |
| Healthcheck   | http://localhost:8000/healthz| —               |
| RabbitMQ UI   | http://localhost:15672       | guest / guest   |
| Banco Postgres| localhost:5432               | Definido no compose |


----------

## Endpoints

### 1. Criar pedido

`curl -X POST http://localhost:8000/orders \`
`-H "Content-Type: application/json" \`
`-d '{"description":"Entrega de notebook"}'` 


**Resposta esperada:**
`{  "order_id":  "1"  }`

----------

### 2. Consultar status de um pedido

`curl -X GET http://localhost:8000/orders/1` 

**Resposta esperada:**

`{  "order_id":  "1",  "description":  "Entrega de notebook",  "status":  "CREATED",  "created_at":  "2025-10-30T10:00:00"  }`

----------

### 3. Consultar histórico de eventos de um pedido

`curl -X GET http://localhost:8000/orders/1/events` 

**Resposta esperada:**

`[  {  "event_type":  "CREATED",  "created_at":  "2025-10-30T10:00:01"  }  ]` 

----------

### 4. Healthcheck (para ver se a API está viva)

`curl -X GET http://localhost:8000/healthz` 

**Resposta esperada:**

`{  "status":  "ok"  }`