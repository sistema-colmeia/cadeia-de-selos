#!/usr/bin/env python3
"""Teste COB-924 trava VA-010-antes-upload (Manchete rodada 17, 2026-12-19).
Casos reais: ordens 15/9/10PT/17v5 postadas sem VA-010 porque SELOS_CANAL
nao exigia va010. Exit 0 = ok."""
import copy, json, os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from protocolo_selos import SELOS_CANAL, va010_embalagem, validar

MD5 = "a" * 32
def estado_manchete(carimbos):
    f = tempfile.NamedTemporaryFile("w", suffix=".json", delete=False)
    json.dump({"carimbos_embalagem": carimbos}, f); f.close()
    return f.name

CARIMBO_OK = {"selo": "VA-010", "id": "EMB-TESTE", "md5": MD5,
              "arquivo": "kit-teste.md",
              "conferido_em": "2026-12-19T12:00:00-03:00",
              "registrado_por": "Manchete"}
def reg_ok():
    return {"md5": MD5, "tipo": "canal", "uploader": "robo-upload",
            "arquivo_kit": "kit-teste.md",
            "selos": {"va010": {"status": "aprovado", "md5": MD5,
                                "carimbo_id": "EMB-TESTE", "dono": "Manchete",
                                "timestamp": "2026-12-19T12:00:00-03:00",
                                "evidencia": "kit conferido item a item",
                                "assinantes": ["Manchete"]}},
            "ato_publicacao": {"upload_iniciado_em": "2026-12-19T12:30:00-03:00"}}

casos = []
def caso(nome, cond):
    casos.append({"caso": nome, "ok": bool(cond)}); assert cond, nome

caso("va010 esta em SELOS_CANAL (causa-raiz COB-924)", "va010" in SELOS_CANAL)
# caso real: registro sem va010 (ordens 15/9/10PT/17v5) bloqueia nomeando VA-010
r = reg_ok(); del r["selos"]["va010"]
f = va010_embalagem(r, estado_manchete([CARIMBO_OK]))
caso("sem va010 bloqueia (caso real 15/9/10PT/17v5)", f and "VA-010" in f[0])
caso("validar() tambem exige va010", any("va010" in b for b in validar(r)["bloqueios"]))
# correto: carimbo Manchete casando no estado, antes do upload, libera o item
caso("va010 Manchete casado antes do upload libera",
     va010_embalagem(reg_ok(), estado_manchete([CARIMBO_OK])) == [])
# declarado no registro mas sem lastro no estado da Manchete bloqueia
f = va010_embalagem(reg_ok(), estado_manchete([]))
caso("va010 sem carimbo no estado Manchete bloqueia", f and "nenhum carimbo" in f[-1])
# auto-assinatura do uploader bloqueia (§23)
r = reg_ok(); r["selos"]["va010"]["dono"] = "robo-upload"
r["selos"]["va010"]["assinantes"] = ["robo-upload"]
caso("va010 auto-assinado pelo uploader bloqueia",
     va010_embalagem(r, estado_manchete([CARIMBO_OK])))
# carimbo retroativo (depois do inicio do upload) bloqueia
c = dict(CARIMBO_OK, conferido_em="2026-12-19T13:00:00-03:00")
f = va010_embalagem(reg_ok(), estado_manchete([c]))
caso("carimbo retroativo pos-upload bloqueia", f and "retroativo" in f[-1])
# outro md5 bloqueia
r = reg_ok(); r["selos"]["va010"]["md5"] = "b" * 32
caso("va010 de outro md5 bloqueia",
     va010_embalagem(r, estado_manchete([CARIMBO_OK])))
# estado da Manchete ilegivel = fail-closed
caso("estado Manchete ilegivel bloqueia fail-closed",
     va010_embalagem(reg_ok(), "/nao/existe/estado.json"))

print(json.dumps(casos, ensure_ascii=False, indent=2))
print(f"{len(casos)}/{len(casos)} OK")
