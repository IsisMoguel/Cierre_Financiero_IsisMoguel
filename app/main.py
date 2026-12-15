from fastapi import FastAPI, Request
from strawberry.fastapi import GraphQLRouter

from app.database import SessionLocal
from app.auth import get_authenticated_user
from app.graphql import schema
from app.seed import seed_database


def get_context(request: Request):
    db = SessionLocal()

    try:
        authorization = request.headers.get("Authorization")

        yield {
            "db": db,
            "authorization": authorization,
        }
    finally:
        db.close()


graphql_app = GraphQLRouter(
    schema,
    context_getter=get_context
)

app = FastAPI(
    title="Cierre Financiero API",
    version="1.0.0"
)


@app.on_event("startup")
def startup():
    seed_database()


app.include_router(
    graphql_app,
    prefix="/graphql"
)


@app.get("/")
def inicio():
    return {
        "proyecto": "Cierre Financiero",
        "estado": "Funcionando",
        "version": "1.0.0"
    }