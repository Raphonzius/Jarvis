"""
JARVIS — Teste isolado do LLM (roda no Windows e no Pi).
Valida a conexao com NVIDIA NIM e a personalidade do JARVIS
sem precisar de microfone, speaker ou binarios.

Uso:
    python scripts/test_llm.py
"""

import sys
from pathlib import Path

# Adiciona raiz do projeto ao path
sys.path.insert(0, str(Path(__file__).parent.parent))

import config

def check_env():
    if not config.NIM_API_KEY or config.NIM_API_KEY.startswith("nvapi-xxx"):
        print("ERRO: NIM_API_KEY nao configurado no .env")
        print("Acesse https://build.nvidia.com e gere sua chave gratuita.")
        sys.exit(1)

def main():
    check_env()

    print("━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━")
    print("  JARVIS — Teste de LLM (NVIDIA NIM)")
    print(f"  Modelo: {config.NIM_MODEL}")
    print("━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━")

    from core.llm import stream_chat

    perguntas = [
        "Ola, Jarvis. Tudo bem?",
        "Me acorde as 07:30.",
        "Qual e a capital da Franca?",
        "Cancela o alarme das 07:30.",
    ]

    for pergunta in perguntas:
        print(f"\n  USER  : {pergunta}")
        print(f"  JARVIS: ", end="", flush=True)
        for sentenca, alarme in stream_chat(pergunta):
            print(sentenca, end=" ", flush=True)
            if alarme:
                print(f"\n  [ALARME DETECTADO: {alarme}]", end="")
        print()

    print("\n━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━")
    print("  Teste concluido com sucesso.")
    print("━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━")


if __name__ == "__main__":
    main()
