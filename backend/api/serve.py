"""Local API entry point used by the portable launcher."""
import uvicorn
from backend.config.paths import API_HOST, API_PORT


def main() -> None:
    uvicorn.run("backend.api.main:app", host=API_HOST, port=API_PORT)


if __name__ == "__main__":
    main()
