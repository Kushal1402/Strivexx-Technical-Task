from fastapi import FastAPI


def create_app() -> FastAPI:
    app = FastAPI(title="Auth API", version="1.0.0")

    @app.get("/healthz", tags=["health"])
    def healthz() -> dict[str, str]:
        return {"status": "ok"}

    return app


app = create_app()
