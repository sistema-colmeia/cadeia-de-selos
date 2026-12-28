#!/usr/bin/env python3
"""Teste COB-495 trava VA-005 Selo de Design do Traco (Portao 4).
Casos reais: registro-selos ordem8-v7 / ordem14-v2-1711 / ordem14-v2-1933
sem campo va005 (Traco rodada 12, 2026-12-18) porque SELOS_CANAL nao
exigia va005. Exit 0 = ok."""
import copy, json, os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from protocolo_selos import SELOS_CANAL, va005_design, validar
from portoes_dez import CATALOGO

BASE = os.path.dirname(os.path.abspath(__file__))
MD5 = "c9447248404c9ce513dbae91a2c60a00"  # ordem14 v2, carimbo real do Traco

def estado_traco(carimbos):
    f = tempfile.NamedTemporaryFile("w", suffix=".json", delete=False)
    json.dump({"carimbos_selo_de_design": carimbos}, f); f.close()
    return f.name

CARIMBO_OK = {"id": "VA005-ORDEM14-V2-2026-12-18", "carimbo": "APROVADO",
              "md5": MD5, "registrado_por": "Traço",
              "evidencia": "§22 leitura visual contato-1fps"}
def reg_ok():
    return {"md5": MD5, "tipo": "canal", "uploader": "fechamento-upload",
            "selos": {"va005": {"status": "aprovado", "md5": MD5,
                                "carimbo_id": "VA005-ORDEM14-V2-2026-12-18",
                                "dono": "Traço", "assinante": "Traço",
                                "assinantes": ["Traço"],
                                "timestamp": "2026-12-18T19:45:01-03:00",
                                "evidencia": "carimbo VA005-ORDEM14-V2 no estado do Traco"}}}

casos = []
def caso(nome, cond):
    casos.append({"caso": nome, "ok": bool(cond)}); assert cond, nome

caso("va005 esta em SELOS_CANAL (causa-raiz COB-495)", "va005" in SELOS_CANAL)
caso("va005 tem catalogo de 10 subportoes", len(CATALOGO.get("va005", [])) == 10)
# casos reais: os 3 registros citados sem campo va005 bloqueiam nomeando VA-005
for nome in ("registro-selos-ordem8-v7-2026-12-18-1341.json",
             "registro-selos-ordem14-v2-2026-12-18-1711.json",
             "registro-selos-ordem14-v2-2026-12-18-1933.json"):
    reg = json.load(open(os.path.join(BASE, nome), encoding="utf-8"))
    assert "va005" not in (reg.get("selos") or {}), nome
    f = va005_design(reg)
    caso(f"registro real sem va005 bloqueia ({nome})", f and "VA-005" in f[0])
    caso(f"validar() exige va005 ({nome})",
         any("va005" in b for b in validar(reg)["bloqueios"]))
# correto: campo va005 completo casando com carimbo real no estado do Traco
caso("va005 Traco casado no estado real libera o item",
     va005_design(reg_ok()) == [])
caso("va005 Traco casado em estado de teste libera",
     va005_design(reg_ok(), estado_traco([CARIMBO_OK])) == [])
# declarado no registro mas sem lastro no estado do Traco bloqueia
f = va005_design(reg_ok(), estado_traco([]))
caso("va005 sem carimbo no estado do Traco bloqueia", f and "nenhum carimbo" in f[-1])
# carimbo reprovado no estado nao vale
c = dict(CARIMBO_OK, carimbo="REPROVADO")
caso("carimbo REPROVADO do Traco bloqueia",
     va005_design(reg_ok(), estado_traco([c])))
# auto-assinatura do uploader bloqueia (§23)
r = reg_ok(); r["selos"]["va005"]["dono"] = "fechamento-upload"
r["selos"]["va005"]["assinante"] = "fechamento-upload"
r["selos"]["va005"]["assinantes"] = ["fechamento-upload"]
caso("va005 auto-assinado pelo uploader bloqueia",
     va005_design(r, estado_traco([CARIMBO_OK])))
# outro md5 bloqueia
r = reg_ok(); r["selos"]["va005"]["md5"] = "b" * 32
caso("va005 de outro md5 bloqueia", va005_design(r, estado_traco([CARIMBO_OK])))
# carimbo_id inventado (nao existe no estado) bloqueia mesmo com md5 certo
r = reg_ok(); r["selos"]["va005"]["carimbo_id"] = "VA005-INVENTADO"
caso("carimbo_id inventado bloqueia", va005_design(r, estado_traco([CARIMBO_OK])))
# sem evidencia bloqueia
r = reg_ok(); r["selos"]["va005"]["evidencia"] = ""
caso("va005 sem evidencia bloqueia", va005_design(r, estado_traco([CARIMBO_OK])))
# estado do Traco ilegivel = fail-closed
caso("estado do Traco ilegivel bloqueia fail-closed",
     va005_design(reg_ok(), "/nao/existe/estado.json"))

print(json.dumps(casos, ensure_ascii=False, indent=2))
print(f"{len(casos)}/{len(casos)} OK")
