"""
Legacy helper script.

O projeto foi migrado para runtime de agente único sem Microsoft Agent Framework.
Use:
    uvicorn src.main:app --reload --port 8000
"""


def main():
    """Exibe instruções de execução após migração para agente único."""
    print("DevUI do Agent Framework não é mais utilizado neste projeto.")
    print("Inicie a API com: uvicorn src.main:app --reload --port 8000")


if __name__ == "__main__":
    main()
