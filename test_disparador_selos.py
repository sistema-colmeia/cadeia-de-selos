#!/usr/bin/env python3
"""Teste do disparador instantâneo de selos + cartas urgentes no Correio
(correção 2026-12-20: disparador não acordava ninguém)."""
import json, os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from disparador_selos import disparar, CADEIA

tmp = tempfile.mkdtemp()
reg = os.path.join(tmp, "disparos.json")
caixas = os.path.join(tmp, "caixas")
# Caixa pré-existente em dict com cartas (formato manchete/veredito) e em
# list (formato traco/selo): os dois têm de ser respeitados.
os.makedirs(caixas)
json.dump({"caixa": "manchete", "cartas": [{"assunto": "antiga"}], "_versao_estado": 3},
          open(os.path.join(caixas, "manchete.json"), "w"))
json.dump([{"assunto": "antiga"}], open(os.path.join(caixas, "traco.json"), "w"))
cand = os.path.join(tmp, "candidato.mp4")
open(cand, "wb").write(b"video-pronto-v1")

d1 = disparar(cand, ordem=17, registro=reg, caixas_dir=caixas)
assert d1["duplicado"] is False and d1["espera_cadencia"] is False
assert d1["pula_qualidade"] is False and len(d1["cadeia"]) == len(CADEIA) == 21
assert all(e["status"] == "disparado_agora" for e in d1["cadeia"])
assert any(e["etapa"] == "va005" and "Traço" in e["dono"] for e in d1["cadeia"])
# cadeia completa do validador: 14 selos + 7 blocos
etapas = {e["etapa"] for e in d1["cadeia"]}
assert {"va010", "selo_ia", "anti_duplicado", "pre_voo_conta", "veredito_100",
        "veredito_2_0", "comparacao_inveja", "governo", "abertura_gancho",
        "camera_drone", "ato_publicacao"} <= etapas
print("1 disparo imediato, cadeia completa 21 etapas (14 selos + 7 blocos), sem cadência OK")

# carta urgente depositada na caixa de cada dono, formato respeitado
assert all(c["status"] == "depositada" for c in d1["cartas"]) and len(d1["cartas"]) == 21
manchete = json.load(open(os.path.join(caixas, "manchete.json")))
assert isinstance(manchete, dict) and manchete["_versao_estado"] == 3
assert manchete["cartas"][0]["assunto"] == "antiga" and len(manchete["cartas"]) == 2
carta = manchete["cartas"][1]
assert carta["urgente"] is True and carta["etapa"] == "va010" and carta["md5"] == d1["md5"]
assert carta["chave_idempotencia"] == f"disparo-selos:{d1['md5']}:va010"
assert "dez subselos" in carta["texto"]
traco = json.load(open(os.path.join(caixas, "traco.json")))
assert isinstance(traco, list) and len(traco) == 2 and traco[1]["etapa"] == "va005"
for caixa in {e["caixa"] for e in d1["cadeia"]}:
    assert os.path.exists(os.path.join(caixas, f"{caixa}.json")), caixa
print("2 carta urgente em cada caixa (list e dict respeitados, chave md5+etapa) OK")

d2 = disparar(cand, ordem=17, registro=reg, caixas_dir=caixas)
assert d2["duplicado"] is True and d2["md5"] == d1["md5"]
assert len(json.load(open(reg))["disparos"]) == 1
assert all(c["status"] == "ja_existia" for c in d2["cartas"])
assert len(json.load(open(os.path.join(caixas, "manchete.json")))["cartas"]) == 2
print("3 mesmo md5 não duplica disparo nem carta (idempotente md5+etapa) OK")

# re-disparo de md5 antigo sem cartas (buraco ordem18 v7): deposita as que faltam
os.unlink(os.path.join(caixas, "veredito.json"))
d2b = disparar(cand, ordem=17, registro=reg, caixas_dir=caixas)
assert d2b["duplicado"] is True
assert any(c["caixa"] == "veredito" and c["status"] == "depositada" for c in d2b["cartas"])
assert os.path.exists(os.path.join(caixas, "veredito.json"))
print("4 re-disparo deposita carta faltante sem duplicar as demais OK")

open(cand, "wb").write(b"video-pronto-v2-corrigido")
d3 = disparar(cand, ordem=17, registro=reg, caixas_dir=caixas)
assert d3["duplicado"] is False and d3["md5"] != d1["md5"]
assert len(json.load(open(reg))["disparos"]) == 2
assert all(c["status"] == "depositada" for c in d3["cartas"])
print("5 arquivo mudou = md5 novo = disparo novo + cartas novas OK")

try:
    disparar(os.path.join(tmp, "nao-existe.mp4"), registro=reg, caixas_dir=caixas)
    raise AssertionError("devia recusar candidato inexistente")
except FileNotFoundError:
    print("6 candidato inexistente recusado, nenhum disparo fantasma OK")

donos = [e["dono"] for e in d1["cadeia"]]
assert any("Veredito" in x for x in donos) and any("nunca o uploader" in x for x in donos)
print("7 donos independentes na cadeia (Veredito, Selo nunca uploader) OK")

# caixa ilegível não é sobrescrita; erro nomeado, demais cartas depositam
open(os.path.join(caixas, "norma.json"), "w").write("{quebrado")
open(cand, "wb").write(b"video-pronto-v3")
d4 = disparar(cand, ordem=17, registro=reg, caixas_dir=caixas)
erro = [c for c in d4["cartas"] if c["status"] == "erro"]
assert len(erro) == 1 and erro[0]["caixa"] == "norma"
assert open(os.path.join(caixas, "norma.json")).read() == "{quebrado"
print("8 caixa ilegível preservada e erro nomeado (fail-closed) OK")
print("RESULTADO 8/8")
