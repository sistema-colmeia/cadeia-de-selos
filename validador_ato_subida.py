#!/usr/bin/env python3
"""Portao obrigatorio no ato da subida. Uso:
validador_ato_subida.py <registro_selos.json> [estado.json]
Exit 0 = liberado; exit 2 = BLOQUEADO, nao postar."""
import json, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from protocolo_selos import validar_no_ato_da_subida
reg = json.load(open(sys.argv[1], encoding="utf-8"))
estado = sys.argv[2] if len(sys.argv) > 2 else os.path.expanduser(
    "~/workspace/automacoes/fechamento/estado.json")
r = validar_no_ato_da_subida(reg, estado)
print(json.dumps(r, ensure_ascii=False, indent=2))
sys.exit(0 if r["liberado"] else 2)
