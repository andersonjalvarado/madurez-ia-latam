"""
Punto de entrada CLI para ejecutar el pipeline Medallion completo.

Uso:
    python run_pipeline.py                    # Pipeline completo
    python run_pipeline.py --layer bronze     # Solo capa Bronze
    python run_pipeline.py --layer silver     # Solo capa Silver
    python run_pipeline.py --layer gold       # Solo capa Gold
    python run_pipeline.py --config path.yaml # Config personalizada
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

# Añadir el directorio raíz al path
sys.path.insert(0, str(Path(__file__).resolve().parent))

from src.shared.config import ConfigManager
from src.shared.factory import ProcessorFactory
from src.shared.logger import AuditLogger


def main() -> None:
    """Ejecuta el pipeline según los argumentos de línea de comandos."""
    parser = argparse.ArgumentParser(
        description="Pipeline Medallion — Modelo de Madurez IA LATAM",
    )
    parser.add_argument(
        "--layer",
        choices=["bronze", "silver", "gold", "all"],
        default="all",
        help="Capa a ejecutar (default: all)",
    )
    parser.add_argument(
        "--config",
        type=str,
        default=None,
        help="Ruta al archivo de configuración YAML",
    )
    args = parser.parse_args()

    # Inicializar
    ConfigManager.reset()
    config = ConfigManager(args.config)
    logger = AuditLogger(log_dir=config.get_project_root() / "logs")
    factory = ProcessorFactory(config=config, audit_logger=logger)

    layers = (
        ["bronze", "silver", "gold"] if args.layer == "all"
        else [args.layer]
    )

    print(f"\n{'='*60}")
    print("  Pipeline Medallion — Modelo de Madurez IA LATAM")
    print(f"  Capas a ejecutar: {', '.join(l.upper() for l in layers)}")
    print(f"{'='*60}\n")

    for layer_name in layers:
        try:
            engine = factory.create_engine(layer_name)
            stats = engine.run()
            print(f"\n  ✅ {layer_name.upper()} completado:")
            print(f"     {json.dumps(stats, indent=2, ensure_ascii=False)}\n")
        except Exception as e:
            print(f"\n  ❌ Error en {layer_name.upper()}: {e}\n")
            if args.layer != "all":
                sys.exit(1)

    print(f"{'='*60}")
    print("  Pipeline finalizado")
    print(f"{'='*60}\n")


if __name__ == "__main__":
    main()
