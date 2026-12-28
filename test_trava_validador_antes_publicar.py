#!/usr/bin/env python3
"""Teste COB-909 trava validador-antes-publicar/anti-rascunho. Exit 0 = ok."""
import copy, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from trava_validador_antes_publicar import validar_antes_publicar, conferir_temporal

MD5 = "c1f01e1df49bf70f04bf460f62034055"
def reg_ok():
    return {"md5": MD5, "selos": {n: {"timestamp": "2026-12-19T12:56:00-03:00"}
             for n in ("selo_ia", "anti_duplicado", "pre_voo_conta")},
            "ato_publicacao": {
                "reserva_idempotencia": {"chave": "49c3a946", "status": "em_andamento",
                    "reivindicada_em": "2026-12-19T12:55:00-03:00"},
                "busca_rascunho_paralelo": {"buscada_em": "2026-12-19T12:55:30-03:00",
                    "encontrados": []},
                "upload_iniciado_em": "2026-12-19T12:59:00-03:00",
                "publicacao_iniciada_em": None, "publicado_em": None}}

casos = []
def caso(nome, cond):
    casos.append({"caso": nome, "ok": bool(cond)}); assert cond, nome

# 1 correto pre libera (sem rascunho)
caso("pre correto sem rascunho libera", validar_antes_publicar(reg_ok()) == [])
# 2 rascunho reconciliado reutilizar antes libera
r = reg_ok(); r["ato_publicacao"]["busca_rascunho_paralelo"]["encontrados"] = [
    {"video_id": "iM758hRylY8", "destino": "reutilizar",
     "reconciliado_em": "2026-12-19T12:58:00-03:00"}]
caso("pre rascunho reutilizado reconciliado libera", validar_antes_publicar(r) == [])
# 3 rascunho sem reconciliar bloqueia (criaria duplicado)
r = reg_ok(); r["ato_publicacao"]["busca_rascunho_paralelo"]["encontrados"] = [
    {"video_id": "iM758hRylY8"}]
caso("pre rascunho nao reconciliado bloqueia", validar_antes_publicar(r))
# 4 sem ato_publicacao bloqueia (registro antigo)
caso("pre sem ato_publicacao bloqueia", validar_antes_publicar({"md5": MD5, "selos": {}}))
# 5 sem reserva bloqueia
r = reg_ok(); del r["ato_publicacao"]["reserva_idempotencia"]
caso("pre sem reserva bloqueia", validar_antes_publicar(r))
# 6 reserva concluida = ja postado, nao repostar
r = reg_ok(); r["ato_publicacao"]["reserva_idempotencia"]["status"] = "concluido"
caso("pre reserva concluida bloqueia repost", validar_antes_publicar(r))
# 7 CASO REAL ordem10 pre retroativo: ja publicado, selos/validador depois
r = reg_ok(); r["video_id"] = "iM758hRylY8"; r["link"] = "https://www.youtube.com/shorts/iM758hRylY8"
r["ato_publicacao"].update({"publicacao_iniciada_em": "2026-12-19T13:07:44-03:00",
                            "publicado_em": "2026-12-19T13:07:44-03:00"})
for n in r["selos"]: r["selos"][n]["timestamp"] = "2026-12-19T13:08:12-03:00"
caso("pre caso real ordem10 ja publicado bloqueia", validar_antes_publicar(r))
# 8 POS caso real: validado 13:09:19 > publicado 13:07:44 reprova
ok, motivos = conferir_temporal(r, {"liberado": True, "md5": MD5,
                                    "validado_em": "2026-12-19T13:09:19-03:00"})
caso("pos caso real ordem10 reprova temporal", not ok and
     any("DEPOIS da publicacao" in m for m in motivos))
# 9 POS correto: selos 12:56 < validado 13:00 < inicio 13:01 < publicado 13:02
r = reg_ok(); r["video_id"] = "iM758hRylY8"
r["ato_publicacao"].update({"publicacao_iniciada_em": "2026-12-19T13:01:00-03:00",
                            "publicado_em": "2026-12-19T13:02:00-03:00"})
r["ato_publicacao"]["busca_rascunho_paralelo"]["encontrados"] = [
    {"video_id": "iM758hRylY8", "destino": "reutilizar",
     "reconciliado_em": "2026-12-19T12:58:00-03:00"}]
ok, motivos = conferir_temporal(r, {"liberado": True, "md5": MD5,
                                    "validado_em": "2026-12-19T13:00:00-03:00"})
caso("pos correto com rascunho reutilizado conforme", ok and motivos == [])
# 10 POS repost: rascunho reutilizado != publicado reprova
r2 = copy.deepcopy(r); r2["video_id"] = "OUTROVIDEO1"
ok, motivos = conferir_temporal(r2, {"liberado": True, "md5": MD5,
                                     "validado_em": "2026-12-19T13:00:00-03:00"})
caso("pos repost rascunho!=publicado reprova", not ok)
# 11 POS sem validado_em reprova (sem prova temporal)
ok, _ = conferir_temporal(r, {"liberado": True, "md5": MD5})
caso("pos sem validado_em reprova", not ok)

print(json.dumps(casos, ensure_ascii=False, indent=2))
print(f"{len(casos)}/{len(casos)} OK")
