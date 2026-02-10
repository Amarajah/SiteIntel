#!/usr/bin/env python3

from argparse import ArgumentParser
from dataclasses import dataclass
from pathlib import Path
from random import choices
from string import ascii_letters, digits


parser = ArgumentParser(description="Initialize SiteIntel project environment")
parser.add_argument("--baseport", type=int, default=3000, help="Base port for services")
parser.add_argument("--overwrite", action="store_true", help="Overwrite existing secrets")
args = parser.parse_args()

PROJECT_ROOT = Path(__file__).resolve().parent.parent

@dataclass
class Secret:
    filename: str
    contents: str | None = None
    key_length: int = 32

    def generate(self) -> str:
        """Generate a random secret if contents not provided."""
        if self.contents is None:
            return "".join(choices(ascii_letters + digits, k=self.key_length))
        return self.contents


def create_directories():
    directories = ["envs", "static", "media", "postgres"]  # For Docker secrets, Django, PostgreSQL
    data_dir = PROJECT_ROOT / "data"
    data_dir.mkdir(exist_ok=True)
    for dirname in directories:
        (data_dir / dirname).mkdir(exist_ok=True)
    print("Directories created")


def create_secrets(secrets: list[Secret], overwrite: bool = False):
    envs_path = PROJECT_ROOT / "data" / "envs"
    for secret in secrets:
        secret_file = envs_path / secret.filename
        if secret_file.exists() and not overwrite:
            print(f"  ⏭ Skipping {secret.filename} (already exists)")
            continue
        secret_file.write_text(secret.generate())
        print(f"Created secret: {secret.filename}")


def create_env_file(baseport: int):
    env_vars = {
        "DEBUG": "True",
        "LOG_LEVEL": "INFO",
        "POSTGRES_PORT": baseport + 1,
        "BACKEND_PORT": baseport + 2,
        "FASTAPI_PORT": baseport + 3,
        "FRONTEND_PORT": baseport + 4,
        "NEXT_PUBLIC_DJANGO_API": f"http://localhost:{baseport + 2}",
        "NEXT_PUBLIC_FASTAPI": f"http://localhost:{baseport + 3}",
    }
    env_file = PROJECT_ROOT / ".env"
    lines = [f"{key}={value}" for key, value in env_vars.items()]
    env_file.write_text("\n".join(lines) + "\n")
    print(f".env file created with baseport={baseport}")


def main():
    print("\nInitializing SiteIntel project environment\n")

    create_directories()

    secrets = [
        Secret("postgres_user", contents="postgres"),
        Secret("postgres_password"),
        Secret("postgres_database", contents="siteintel"),
        Secret("django_secret_key", key_length=64),
    ]
    create_secrets(secrets, overwrite=args.overwrite)

    create_env_file(args.baseport)

    print("\nSetup complete!")
    print("Next steps:")
    print("  1. Review generated secrets in data/envs/")
    print("  2. Run: ./compose.sh up --build")
    print("  3. Your ports are based on baseport:", args.baseport)
    print("     Backend:", args.baseport + 2)
    print("     FastAPI:", args.baseport + 3)
    print("     Frontend:", args.baseport + 4)

if __name__ == "__main__":
    main()
