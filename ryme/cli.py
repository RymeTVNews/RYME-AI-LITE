"""Chat en terminal : python -m ryme.cli"""
from . import orchestrator

if __name__ == "__main__":
    hist = orchestrator.new_session()
    print("RYME AI prêt. Tapez 'exit' pour quitter.")
    while True:
        q = input("\nVous > ").strip()
        if q.lower() in {"exit", "quit"}:
            break
        if q:
            out = orchestrator.run(hist, q)
            print("\nRYME >", out["reply"])
            for u in out["images"]:
                print("Image :", u)
