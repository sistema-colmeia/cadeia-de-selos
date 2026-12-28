#!/usr/bin/env python3
"""Teste fail-closed dez subportoes (2026-12-19). Exit 0 = todos passam."""
import copy, json, os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from portoes_dez import CATALOGO, TRAVA_PORTOES, validar_portoes_dez, esqueleto
from protocolo_selos import SELOS_CANAL, validar_no_ato_da_subida

MD5 = "a" * 32
def registro_completo():
    portoes = {}
    for p in SELOS_CANAL:
        subs = {}
        for i, (fid, _n, _c) in enumerate(CATALOGO[p]):
            subs[fid] = {"status": "aprovado", "md5": MD5,
                         "evidencia": f"prova {p}/{fid}", "resultado_medido": "medido ok",
                         "carimbo_id": f"{p}-{fid}-1", "dono": f"conferente-{p}-{i}",
                         "timestamp": "2026-12-19T07:00:00-03:00"}
        portoes[p] = {"subselos": subs,
                      "selo_11": {"status": "aprovado", "md5": MD5, "evidencia": "prova 11",
                                  "quantitativo": "10/10", "carimbo_id": f"{p}-11-1",
                                  "dono": f"liberador-{p}",
                                  "timestamp": "2026-12-19T07:01:00-03:00"}}
    for p in TRAVA_PORTOES:  # trava anti-humanoide aprovada (2026-12-23)
        portoes[p]["trava_anti_humanoide"] = {
            "status": "aprovado", "md5": MD5,
            "evidencia": f"prova {p}/trava", "resultado_medido": "sem humanoide; estetica do canal confere",
            "carimbo_id": f"{p}-trava-1", "dono": f"conferente-{p}-trava",
            "timestamp": "2026-12-19T07:00:30-03:00"}
    return {"md5": MD5, "tipo": "canal", "produtor": "produtor-x",
            "uploader": "uploader-y", "portoes": portoes}

casos = []
def caso(nome, reg, espera_liberado):
    faltas, retornos, resumo = validar_portoes_dez(reg, SELOS_CANAL)
    ok = (not faltas) == espera_liberado
    casos.append({"caso": nome, "ok": ok, "faltas": len(faltas),
                  "retornos": len(retornos),
                  "operacao_continua": all(r["operacao_continua"] for r in retornos)})
    return faltas, retornos, resumo

# catalogo: cada portao exatamente 10 fatores unicos
assert all(len(v) == 10 and len({f[0] for f in v}) == 10 for v in CATALOGO.values()), "catalogo != 10"
casos.append({"caso": "catalogo 10 fatores/portao", "ok": True,
              "portoes": len(CATALOGO), "fatores": sum(len(v) for v in CATALOGO.values())})
# naturalidade definida pelo dono presente no audio
assert any(f[0] == "naturalidade" and "sem precisar pensar" in f[2]
           for f in CATALOGO["va008"])
casos.append({"caso": "naturalidade (definicao do dono) no va008", "ok": True})

base = registro_completo()
f, r, resumo = caso("completo 10/10+11 em todos os portoes", base, True)
assert all(v["quantitativo"] == "10/10+11" for v in resumo.values())

reg = copy.deepcopy(base); del reg["portoes"]["va008"]["subselos"]["naturalidade"]
f, r, _ = caso("falta 1 subselo (naturalidade)", reg, False)
assert any("naturalidade" in x for x in f) and r and r[0]["destino"] == "correcao"

reg = copy.deepcopy(base); reg["portoes"]["p57"]["subselos"]["sem_loop"]["status"] = "reprovado"
caso("subselo reprovado (loop) mesmo com 11o assinado", reg, False)

reg = copy.deepcopy(base)
reg["portoes"]["va007"]["subselos"]["sem_clone"]["dono"] = \
    reg["portoes"]["va007"]["subselos"]["anatomia"]["dono"]
caso("dono repetido (nao provou para dez distintos)", reg, False)

reg = copy.deepcopy(base)
reg["portoes"]["filtro_final"]["selo_11"]["dono"] = "produtor-x"
caso("11o assinado pelo produtor", reg, False)

reg = copy.deepcopy(base)
reg["portoes"]["coerencia_movimento_id"]["subselos"]["sem_t_pose"]["md5"] = "b" * 32
caso("subselo de outro md5", reg, False)

reg = copy.deepcopy(base); reg["portoes"] = {}
f, r, _ = caso("sem portoes (registro antigo)", reg, False)
assert len(r) == len(SELOS_CANAL)  # todos voltam, operacao continua

reg = {"md5": MD5, "portoes": esqueleto(MD5, SELOS_CANAL)}
caso("esqueleto pendente nasce bloqueado", reg, False)

# TRAVA ANTI-HUMANOIDE (ordem do dono, 2026-12-23, caso ordem 27 v5)
reg = copy.deepcopy(base); del reg["portoes"]["va005"]["trava_anti_humanoide"]
f, r, _ = caso("trava anti-humanoide ausente no va005", reg, False)
assert any("TRAVA ANTI-HUMANOIDE va005" in x for x in f)
assert any("trava_anti_humanoide" in (rr.get("subportoes_reprovados_ou_faltantes") or [])
           for rr in r if rr["portao"] == "va005")

reg = copy.deepcopy(base); reg["portoes"]["p57"]["trava_anti_humanoide"]["status"] = "reprovado"
f, r, _ = caso("trava anti-humanoide reprovada no p57 (humanoide)", reg, False)
assert any("TRAVA ANTI-HUMANOIDE p57" in x for x in f)

reg = copy.deepcopy(base); reg["portoes"]["va005"]["trava_anti_humanoide"]["dono"] = "produtor-x"
caso("trava anti-humanoide conferida pelo produtor", reg, False)

reg = copy.deepcopy(base); reg["portoes"]["p57"]["trava_anti_humanoide"]["md5"] = "b" * 32
caso("trava anti-humanoide de outro md5", reg, False)

# integracao: validador do ato bloqueia registro antigo sem dez-subportoes
with tempfile.TemporaryDirectory() as td:
    estado = os.path.join(td, "estado.json"); json.dump({}, open(estado, "w"))
    r_ato = validar_no_ato_da_subida({"md5": MD5, "tipo": "canal", "selos": {}}, estado)
    ok = (not r_ato["liberado"] and r_ato["dez_subportoes"]["operacao_continua"]
          and any(x.startswith("dez-subportoes") for x in r_ato["bloqueios"]))
    casos.append({"caso": "validador ato subida bloqueia sem 10/10+11", "ok": ok,
                  "retornos": len(r_ato["dez_subportoes"]["retornos_correcao"])})

print(json.dumps(casos, ensure_ascii=False, indent=2))
falhou = [c for c in casos if not c["ok"]]
print(f"{len(casos)-len(falhou)}/{len(casos)} OK")
sys.exit(1 if falhou else 0)
