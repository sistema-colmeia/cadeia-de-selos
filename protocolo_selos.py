#!/usr/bin/env python3
"""Protocolo dos Selos Completos (Jarvis, 2026-12-18).
LIBERADO só com selo completo vigente sobre o mesmo md5 + confirmação do
Veredito. Invalidação vigente, selo condicional/parcial, uploader assinando
o próprio upload ou assinatura duplicada = BLOQUEADO nomeando o item.
Carta: cerebro/PROTOCOLO-SELOS-COMPLETOS.md (dois cérebros).
"""
import json, sys

SELOS_CANAL = ["quintuplos", "va005", "va007", "va008", "va009", "va010", "p57",
               "coerencia_movimento_id", "filtro_final", "selo_master",
               "selo_ia", "anti_duplicado", "pre_voo_conta",
               "veredito_confirmacao"]
SELOS_SHOP = ["asmodeus_selo_completo", "veredito_confirma_asmodeus",
              "prova_uso_real", "selo_narracao_ouvido",
              "ancora_preco_estoque", "publi"]
VALIDOS = {"aprovado", "valido", "confirmado", "emitido", "ok"}

# --- Trava escalonada + Veredito 100% (dono Hiago, 2026-12-19 03:35 -03) ---
# Tudo nasce com trava. Defeito que rompe uma trava ganha +3 em cima;
# rompeu as 3, +10; rompeu, +100; rompeu, +1000. Escalonamento aumenta
# a FORCA da trava, nunca o tempo de conferencia: cada trava e
# verificacao mecanica automatica sobre o md5, independente, e qualquer
# uma bloqueia sozinha (fail-closed). Passou de uma, nao passa da outra.
# Contador de rompimento por tipo de defeito persistido no estado do
# Fechamento (chave trava_escalonada), dedupe por md5+tipo.
import hashlib, time

ESCALA_TRAVAS = [1, 3, 10, 100, 1000]

def nivel_travas(rompimentos):
    return ESCALA_TRAVAS[min(int(rompimentos or 0), len(ESCALA_TRAVAS) - 1)]

def gerar_cadeia_hash(md5, evidencia, voltas=1000):
    h = f"{md5}:{evidencia}".encode()
    for _ in range(voltas):
        h = hashlib.sha256(h).hexdigest().encode()
    return h.decode()

def classificar_defeito(falta):
    f = falta.lower()
    if "sem evidencia" in f: return "carimbo_sem_evidencia"
    if "invalidacao" in f or "reprovacao" in f: return "invalidacao_veredito"
    if "outro md5" in f: return "selo_outro_md5"
    if "uploader" in f or "duplicada" in f or "upload2" in f: return "assinatura_indevida"
    if "va-010" in f or "embalagem" in f: return "va010_embalagem_ausente"
    if "va-005" in f or "va005" in f: return "va005_design_ausente"
    if "veredito 100" in f: return "veredito_abaixo_100"
    if "ausente" in f: return "selo_ausente"
    if "nao vigente" in f: return "selo_nao_vigente"
    return "outro"

def _ler_trava_escalonada(caminho_estado):
    try:
        d = json.load(open(caminho_estado, encoding="utf-8"))
        return d.get("trava_escalonada") or {}
    except Exception:
        return {}

def _registrar_rompimentos(caminho_estado, md5, tipos):
    """Sobe contador/nivel por tipo, dedupe md5+tipo. Escrita protegida."""
    if not tipos or not caminho_estado or not os.path.exists(caminho_estado):
        return {}
    try:
        sys.path.insert(0, os.path.expanduser("~/workspace/automacoes/biblioteca-colmeia"))
        from colmeia_base import EstadoProtegido
        ep = EstadoProtegido(caminho_estado)
        resultado = {}
        def mut(d):
            te = d.setdefault("trava_escalonada", {"defeitos": {}, "historico": []})
            for tipo in tipos:
                reg_d = te["defeitos"].setdefault(tipo, {"rompimentos": 0, "md5s": []})
                if md5 and md5 not in reg_d["md5s"]:
                    reg_d["md5s"].append(md5)
                    reg_d["rompimentos"] += 1
                    from datetime import datetime
                    from zoneinfo import ZoneInfo
                    reg_d["ultimo_rompimento"] = datetime.now(ZoneInfo("America/Sao_Paulo")).isoformat(timespec="seconds")
                    te["historico"].append({"tipo": tipo, "md5": md5,
                        "rompimentos": reg_d["rompimentos"],
                        "nivel_travas": nivel_travas(reg_d["rompimentos"]),
                        "em": reg_d["ultimo_rompimento"]})
                reg_d["nivel_travas"] = nivel_travas(reg_d["rompimentos"])
                resultado[tipo] = dict(reg_d)
        ep.atualizar(mut, epoca=int(time.time()))
        return resultado
    except Exception as e:
        return {"erro_registro_rompimento": str(e)}

def travas_escalonadas(reg, caminho_estado):
    """Verificacoes mecanicas extras conforme nivel de cada defeito ja
    rompido. Rapidas, automaticas, independentes, fail-closed."""
    faltas, aplicadas = [], {}
    te = _ler_trava_escalonada(caminho_estado)
    defeitos = te.get("defeitos") or {}
    selos = reg.get("selos") or {}
    exigidos = SELOS_CANAL + (SELOS_SHOP if reg.get("tipo") == "shop" else [])
    # nivel vigente mais alto entre defeitos de carimbo/selo
    nivel = 1
    for tipo, info in defeitos.items():
        nivel = max(nivel, nivel_travas(info.get("rompimentos", 0)))
    aplicadas["nivel_travas_vigente"] = nivel
    aplicadas["defeitos"] = {t: {"rompimentos": i.get("rompimentos", 0),
        "nivel_travas": nivel_travas(i.get("rompimentos", 0))}
        for t, i in defeitos.items()}
    if nivel >= 3:
        for nome in exigidos:
            s = selos.get(nome) or {}
            if not s.get("carimbo_id"):
                faltas.append(f"trava nivel {nivel}: selo sem carimbo_id: {nome}")
            ev = str(s.get("evidencia") or "")
            if ev.startswith(("~", "/")) and not os.path.exists(os.path.expanduser(ev)):
                faltas.append(f"trava nivel {nivel}: evidencia nao localizada: {nome}")
    if nivel >= 10:
        for nome in exigidos:
            s = selos.get(nome) or {}
            if not s.get("dono"):
                faltas.append(f"trava nivel {nivel}: selo sem dono registrado: {nome}")
            if not s.get("timestamp"):
                faltas.append(f"trava nivel {nivel}: selo sem timestamp: {nome}")
            if s.get("md5") != reg.get("md5"):
                faltas.append(f"trava nivel {nivel}: selo sem md5 exato do candidato: {nome}")
    if nivel >= 100:
        for nome in exigidos:
            s = selos.get(nome) or {}
            ev = str(s.get("evidencia") or "")
            esperado = hashlib.sha256(ev.encode()).hexdigest()
            if s.get("evidencia_hash") != esperado:
                faltas.append(f"trava nivel {nivel}: evidencia_hash nao confere: {nome}")
    if nivel >= 1000:
        for nome in exigidos:
            s = selos.get(nome) or {}
            ev = str(s.get("evidencia") or "")
            if s.get("cadeia_hash") != gerar_cadeia_hash(reg.get("md5"), ev):
                faltas.append(f"trava nivel {nivel}: cadeia_hash (1000 verificacoes) nao confere: {nome}")
    return faltas, aplicadas

def veredito_100(reg):
    """Nada passa do Veredito abaixo de 100% de certeza de video completo."""
    v = reg.get("veredito_100") or {}
    faltas = []
    if v.get("certeza_pct") != 100:
        faltas.append(f"veredito 100: certeza {v.get('certeza_pct')} != 100, nao passa")
    for campo in ("mapa_planos_igual_renderizado", "narracao_palavra_por_palavra",
                  "movimento_integral_carimbo_id", "selos_completos_mesmo_md5"):
        if not v.get(campo):
            faltas.append(f"veredito 100: sem confirmacao de {campo}")
    if v.get("md5") != reg.get("md5"):
        faltas.append("veredito 100: confirmacao de outro md5")
    return faltas


def veredito_2_0(reg):
    """Veredito perdeu poder (dono Hiago, 2026-12-19 03:36 -03): o Veredito
    julga, mas nao libera sozinho. Nada passa sem o VEREDITO 2.0, auxiliar
    acima dele, confirmar 100% de certeza de video completo sobre o md5."""
    v = reg.get("veredito_2_0") or {}
    faltas = []
    if not v.get("assinatura_id"):
        faltas.append("veredito 2.0: sem assinatura do Veredito 2.0, bloqueado (Veredito nao libera sozinho)")
    if v.get("certeza_pct") != 100:
        faltas.append(f"veredito 2.0: certeza {v.get('certeza_pct')} != 100, nao passa")
    for campo in ("mapa_planos_igual_renderizado", "narracao_palavra_por_palavra",
                  "movimento_integral_carimbo_id", "selos_completos_mesmo_md5"):
        if not v.get(campo):
            faltas.append(f"veredito 2.0: sem confirmacao de {campo}")
    if v.get("md5") != reg.get("md5"):
        faltas.append("veredito 2.0: assinatura de outro md5")
    assinante = str(v.get("assinante") or "").lower()
    if assinante in ("veredito", "filtro_final") or (reg.get("uploader") and assinante == str(reg["uploader"]).lower()):
        faltas.append("veredito 2.0: assinante nao pode ser o Veredito nem o uploader")
    return faltas

def sistema_inveja(reg):
    """Sistema Inveja (dono Hiago, 2026-12-19 03:36 -03): entrega sem
    comparacao registrada contra referencial superior = entrega invalida."""
    c = reg.get("comparacao_inveja") or {}
    faltas = []
    if not c.get("referencial_superior"):
        faltas.append("sistema inveja: sem comparacao registrada contra referencial superior, entrega invalida")
    if c.get("resultado") not in ("igualou", "superou"):
        faltas.append(f"sistema inveja: resultado {c.get('resultado')} abaixo do referencial, refazer sozinho")
    if c.get("md5") != reg.get("md5"):
        faltas.append("sistema inveja: comparacao de outro md5")
    return faltas


def governo(reg):
    """Sistema Governo (dono Hiago, 2026-12-19 03:40 -03): lei unica
    (constituicao citada pelo md5 vigente), separacao de poderes (produtor,
    conferente, liberador e fiscal distintos), assinatura unica de quem
    fez (falsa = tribunal), fiscalizacao independente aprovada e entrega
    registrada no censo. Fiscal nao produz nem confere video: so audita
    contra a constituicao e trava na hora. Fail-closed."""
    import os as _os
    faltas = []
    g = reg.get("governo") or {}
    caminho = _os.path.expanduser("~/workspace/cerebro/CONSTITUICAO.md")
    md5_const = (hashlib.md5(open(caminho, "rb").read()).hexdigest()
                 if _os.path.exists(caminho) else None)
    if not md5_const or g.get("constituicao_md5") != md5_const:
        faltas.append("governo: entrega sem citar a constituicao vigente "
                      "(lei fora da constituicao nao vale)")
    papeis = {p: str(g.get(p) or "").strip().lower()
              for p in ("produtor", "conferente", "liberador", "fiscal")}
    if not all(papeis.values()):
        faltas.append(f"governo: separacao de poderes incompleta {papeis}")
    elif len(set(papeis.values())) != 4:
        faltas.append(f"governo: separacao de poderes violada {papeis} "
                      "(quem produz nao confere, quem confere nao libera, "
                      "quem libera nao fiscaliza)")
    a = g.get("assinatura_entrega") or {}
    if not a.get("robo") or not a.get("entrega_id") or not a.get("assinatura"):
        faltas.append("governo: entrega sem assinatura de quem fez = invalida")
    elif a["assinatura"] != hashlib.sha256(
            f"{a['robo']}|{reg.get('md5')}|{a['entrega_id']}".encode()).hexdigest():
        faltas.append("governo: ASSINATURA FALSA = tribunal imediato "
                      f"(robo {a.get('robo')}, entrega {a.get('entrega_id')})")
    if a.get("md5") and a["md5"] != reg.get("md5"):
        faltas.append("governo: assinatura de outro md5")
    f = g.get("fiscalizacao") or {}
    if f.get("resultado") != "aprovado" or not f.get("auditoria_id"):
        faltas.append("governo: sem fiscalizacao independente aprovada")
    if f.get("md5") != reg.get("md5"):
        faltas.append("governo: fiscalizacao de outro md5")
    if not g.get("censo_registro_id"):
        faltas.append("governo: entrega fora do censo/registro publico")
    # Lei do Dono (Art. 14, ordem 2026-12-19 03:47): robo nao muda lei;
    # mudanca sem ordem expressa do dono citada = bloqueado; entrega sem
    # artigo/regra que autorizou = bloqueada.
    ml = g.get("mudanca_lei")
    if ml:
        ordem = ml.get("ordem_dono") or {}
        if not ordem.get("data_hora") or not ordem.get("frase"):
            faltas.append("lei-do-dono: mudanca de lei sem ordem expressa "
                          "do dono citada (data/hora + frase) = bloqueada; "
                          "proposta registrada, nunca aplicada")
    if not str(g.get("artigo_autorizacao") or "").strip():
        faltas.append("lei-do-dono: entrega sem artigo/regra que "
                      "autorizou a acao = bloqueada")
    return faltas


def va010_embalagem(reg, caminho_estado_manchete=None):
    """VA-010 Selo de Embalagem da Manchete (COB-924, Manchete rodada 17
    2026-12-19 13:45): ordens 15/9/10PT/17v5 postadas SEM VA-010 porque
    SELOS_CANAL tinha va007/va008/va009 e NAO va010 — o validador do ato
    da subida nunca exigiu o carimbo. Trava mecanica fail-closed:
    selos.va010 vigente no mesmo md5, assinado pela Manchete (nunca pelo
    uploader/produtor, §23) E carimbo correspondente no estado oficial
    da Manchete (carimbos_embalagem, registrado_por=Manchete), casando
    por carimbo_id, md5 ou arquivo do kit, conferido ANTES do inicio do
    upload. Sem carimbo retroativo: carimbo depois do upload bloqueia.
    Retorna lista de bloqueios (vazia = VA-010 provado antes do upload)."""
    import os as _os
    from datetime import datetime as _dt, timezone as _tz, timedelta as _td
    faltas = []
    s = (reg.get("selos") or {}).get("va010")
    if not isinstance(s, dict):
        return ["VA-010 embalagem: selo va010 ausente no registro — kit sem "
                "carimbo da Manchete nao vai pro Robo de Upload (COB-924)"]
    if str(s.get("status", "")).lower() not in VALIDOS:
        faltas.append(f"VA-010 embalagem: selo nao vigente ({s.get('status')})")
    if s.get("md5") != reg.get("md5"):
        faltas.append("VA-010 embalagem: carimbo de outro md5 "
                      f"({s.get('md5')} != {reg.get('md5')})")
    if not s.get("evidencia"):
        faltas.append("VA-010 embalagem: selo sem evidencia (kit conferido "
                      "item a item: titulo/descricao/hashtags/capa/catalogo)")
    assinantes = [str(a).lower() for a in (s.get("assinantes") or [])]
    dono = str(s.get("dono") or s.get("registrado_por") or "").lower()
    if "manchete" not in dono and not any("manchete" in a for a in assinantes):
        faltas.append("VA-010 embalagem: carimbo nao assinado pela Manchete "
                      f"(dono={s.get('dono')} assinantes={s.get('assinantes')}) §23")
    up = str(reg.get("uploader") or "").lower()
    if up and (up == dono or up in assinantes):
        faltas.append("VA-010 embalagem: uploader assinou a propria embalagem §23")
    # cruzamento mecanico com o estado oficial da Manchete
    caminho = (caminho_estado_manchete or reg.get("va010_estado_manchete")
               or _os.path.expanduser("~/workspace/automacoes/manchete/estado.json"))
    try:
        estado_m = json.load(open(caminho, encoding="utf-8"))
        carimbos = estado_m.get("carimbos_embalagem") or []
    except Exception:
        return faltas + [f"VA-010 embalagem: estado da Manchete ilegivel "
                         f"({caminho}) — fail-closed, sem carimbo nao sobe"]
    kit_refs = {str(x) for x in (reg.get("kit"), reg.get("arquivo_kit"),
                                 s.get("arquivo"), s.get("kit")) if x}
    casado = None
    for c in carimbos:
        if str(c.get("selo", "")).upper() != "VA-010":
            continue
        if "manchete" not in str(c.get("registrado_por") or "").lower():
            continue
        if ((s.get("carimbo_id") and c.get("id") == s.get("carimbo_id"))
                or (c.get("md5") and c.get("md5") == reg.get("md5"))
                or (c.get("arquivo") and str(c.get("arquivo")) in kit_refs)):
            casado = c
            break
    if not casado:
        faltas.append("VA-010 embalagem: nenhum carimbo VA-010 da Manchete "
                      "casa com este md5/kit no estado oficial "
                      f"({caminho}, carimbos={[c.get('id') for c in carimbos]}) "
                      "— carimbo declarado no registro sem lastro nao vale")
        return faltas
    # temporal: carimbo ANTES do upload (retroativo proibido)
    def _ts(v):
        try:
            d = _dt.fromisoformat(str(v).replace("Z", "+00:00"))
        except Exception:
            return None
        return d if d.tzinfo else d.replace(tzinfo=_tz(_td(hours=-3)))
    conferido = _ts(casado.get("conferido_em")) or _ts(s.get("timestamp"))
    if not conferido:
        faltas.append("VA-010 embalagem: carimbo sem conferido_em/timestamp "
                      "(sem prova temporal antes do upload)")
    ato = reg.get("ato_publicacao") or {}
    inicio_up = _ts(ato.get("upload_iniciado_em")) or _ts(ato.get("publicacao_iniciada_em"))
    if conferido and inicio_up and conferido >= inicio_up:
        faltas.append("VA-010 embalagem: carimbo conferido DEPOIS do inicio "
                      f"do upload ({conferido.isoformat()} >= "
                      f"{inicio_up.isoformat()}) — carimbo retroativo proibido")
    return faltas


def va005_design(reg, caminho_estado_traco=None):
    """VA-005 Selo de Design do Traco (COB-495, Traco rodada 12
    2026-12-18): registros de selos (ordem8-v7, ordem14-v2-1711/1933)
    nao tinham campo va005 — o Portao 4 nao constava no registro que o
    Selo Master confere, porque SELOS_CANAL tinha va007/va008/va009/
    va010 e NAO va005. Trava mecanica fail-closed: selos.va005
    {status, md5, evidencia, assinante Traco} vigente no mesmo md5,
    assinado pelo Traco (nunca pelo uploader/produtor, §23) E carimbo
    APROVADO correspondente no estado oficial do Traco
    (carimbos_selo_de_design, registrado_por=Traco), casando por
    carimbo_id (quando declarado, so ele vale) ou md5. Carimbo
    declarado no registro sem lastro no estado do Traco nao vale.
    Retorna lista de bloqueios (vazia = VA-005 provado)."""
    import os as _os, unicodedata as _ud
    def _norm(x):
        return "".join(c for c in _ud.normalize("NFKD", str(x or ""))
                       if not _ud.combining(c)).strip().lower()
    s = (reg.get("selos") or {}).get("va005")
    if not isinstance(s, dict):
        return ["VA-005 design: selo va005 ausente no registro — Portao 4 "
                "(Selo de Design do Traco) nao consta; sem carimbo do "
                "Traco nao passa do Selo Master (COB-495)"]
    faltas = []
    if str(s.get("status", "")).lower() not in VALIDOS:
        faltas.append(f"VA-005 design: selo nao vigente ({s.get('status')})")
    if s.get("md5") != reg.get("md5"):
        faltas.append("VA-005 design: carimbo de outro md5 "
                      f"({s.get('md5')} != {reg.get('md5')})")
    if not s.get("evidencia"):
        faltas.append("VA-005 design: selo sem evidencia (§22 leitura "
                      "visual do Traco contra a folha/molde)")
    assinantes = [_norm(a) for a in (s.get("assinantes") or [])]
    dono = _norm(s.get("dono") or s.get("assinante") or s.get("registrado_por"))
    if "traco" not in dono and not any("traco" in a for a in assinantes):
        faltas.append("VA-005 design: carimbo nao assinado pelo Traco "
                      f"(dono={s.get('dono')} assinante={s.get('assinante')} "
                      f"assinantes={s.get('assinantes')}) §23")
    for papel in ("uploader", "produtor"):
        quem = _norm(reg.get(papel))
        if quem and (quem == dono or quem in assinantes):
            faltas.append(f"VA-005 design: {papel} assinou o proprio design §23")
    caminho = (caminho_estado_traco or reg.get("va005_estado_traco")
               or _os.path.expanduser("~/workspace/automacoes/traco/estado.json"))
    try:
        estado_t = json.load(open(caminho, encoding="utf-8"))
        carimbos = estado_t.get("carimbos_selo_de_design") or []
    except Exception:
        return faltas + [f"VA-005 design: estado do Traco ilegivel "
                         f"({caminho}) — fail-closed, sem carimbo nao passa"]
    casado = None
    for c in carimbos:
        if "traco" not in _norm(c.get("registrado_por")):
            continue
        if not _norm(c.get("carimbo")).startswith("aprovado"):
            continue
        if s.get("carimbo_id"):
            if c.get("id") == s.get("carimbo_id"):
                casado = c; break
        elif c.get("md5") and c.get("md5") == reg.get("md5"):
            casado = c; break
    if not casado:
        faltas.append("VA-005 design: nenhum carimbo VA-005 APROVADO do "
                      "Traco casa com este carimbo_id/md5 no estado oficial "
                      f"({caminho}, carimbo_id={s.get('carimbo_id')}, "
                      f"md5={reg.get('md5')}) — carimbo declarado no "
                      "registro sem lastro nao vale")
        return faltas
    if casado.get("md5") != reg.get("md5"):
        faltas.append("VA-005 design: carimbo do Traco de outro md5 "
                      f"({casado.get('id')}: {casado.get('md5')} != "
                      f"{reg.get('md5')})")
    if not casado.get("evidencia"):
        faltas.append(f"VA-005 design: carimbo {casado.get('id')} sem "
                      "evidencia §22 no estado do Traco")
    return faltas


def validar(reg):
    faltas = []
    if not reg.get("md5"):
        faltas.append("md5 ausente")
    selos = reg.get("selos") or {}
    exigidos = SELOS_CANAL + (SELOS_SHOP if reg.get("tipo") == "shop" else [])
    for nome in exigidos:
        s = selos.get(nome)
        if not isinstance(s, dict):
            faltas.append(f"selo ausente: {nome}"); continue
        if str(s.get("status", "")).lower() not in VALIDOS:
            faltas.append(f"selo nao vigente ({s.get('status')}): {nome}")
        if s.get("md5") and reg.get("md5") and s["md5"] != reg["md5"]:
            faltas.append(f"selo de outro md5: {nome}")
        if not s.get("evidencia"):
            faltas.append(f"selo sem evidencia: {nome}")
    # Veredito maior instancia: invalidacao vigente mata o selo do md5
    for inv in reg.get("invalidacoes") or []:
        if inv.get("vigente", True) and inv.get("md5", reg.get("md5")) == reg.get("md5"):
            faltas.append(f"invalidacao vigente do Veredito: {inv.get('id','sem-id')}")
    if reg.get("veredito_reprovacao_vigente"):
        faltas.append("reprovacao vigente do Veredito (maior instancia)")
    # VA-014: uploader nunca assina; assinatura unica por md5
    up = reg.get("uploader")
    for nome in ("filtro_final", "selo_master"):
        assinantes = (selos.get(nome) or {}).get("assinantes") or []
        if len(assinantes) > 1:
            faltas.append(f"assinatura duplicada: {nome}")
        if up and up in assinantes:
            faltas.append(f"uploader assinou o proprio upload: {nome}")
    return {"liberado": not faltas, "bloqueios": faltas,
            "md5": reg.get("md5"), "tipo": reg.get("tipo", "canal")}

if __name__ == "__main__":
    with open(sys.argv[1], encoding="utf-8") as f:
        resultado = validar(json.load(f))
    print(json.dumps(resultado, ensure_ascii=False, indent=2))
    sys.exit(0 if resultado["liberado"] else 2)

# --- Ato da subida (Jarvis 2026-12-18, brecha upload2 ordem11) ---
# Rele o estado AO VIVO no instante da subida: invalidacao/reprovacao
# vigente sobre o md5 mata qualquer selo, inclusive reassinatura
# posterior (upload2) — selo invalidado nao ressuscita sem o Veredito
# levantar a invalidacao explicitamente sobre aquele md5.
import os, re
MARCAS_INVALIDACAO = ("INVALIDAD", "INVALIDA_PRA_UPLOAD", "INVALIDOS",
                      "NAO POSTAR", "NÃO POSTAR",
                      "REPROVADO_PROVISORIO", "VA-2026-12-18-014")

def invalidacoes_vivas_no_estado(md5, caminho_estado):
    achados = []
    if not md5 or not caminho_estado or not os.path.exists(caminho_estado):
        return ["estado ao vivo ilegivel no ato da subida: " + str(caminho_estado)]
    texto = open(caminho_estado, encoding="utf-8", errors="ignore").read()
    baixo = texto.lower()
    # Levantamento SO vale escopado neste md5: a frase de levantamento tem
    # que citar este md5 na mesma janela. (Furo ordem11 v8 22:20: o teste
    # antigo era global — "invalidacao levantada" da ordem14 em qualquer
    # lugar do estado + prefixo do md5 em qualquer lugar = liberava tudo.)
    levantamentos = []
    for m in re.finditer(r"invalidacao levantada", baixo):
        janela = baixo[m.start(): m.start()+160]
        # so o PRIMEIRO md5 citado apos a frase e o escopo do levantamento;
        # outro md5 vizinho na mesma janela nao levanta este (COB-554)
        citado = re.search(r"md5[: ]+([0-9a-f]{8})", janela)
        if citado and citado.group(1) == md5[:8].lower() and "veredito" in janela:
            levantamentos.append(m.start())
    ultimo_levantamento = max(levantamentos) if levantamentos else -1
    # janelas ao redor de cada mencao ao md5 (completo ou prefixo 8)
    for m in re.finditer(re.escape(md5[:8]), texto):
        # janela estreita: marca de outra ordem/md5 vizinho no mesmo estado
        # nao invalida este md5 (falso positivo ordem8 13:41); invalidacao
        # real cita a marca junto do md5 alvo.
        janela = texto[max(0, m.start()-160): m.end()+160]
        if "tambem marcou" in janela or "nao invalida" in janela:
            continue  # registro meta do falso positivo, nao invalidacao
        # mencao ao md5 DENTRO da frase de levantamento escopado nele nao
        # re-dispara a invalidacao antiga vizinha (COB-554 teste 2026-12-18)
        if any(pos <= m.start() <= pos + 400 for pos in levantamentos):
            continue
        for marca in MARCAS_INVALIDACAO:
            if marca in janela and m.start() > ultimo_levantamento:
                achados.append(f"invalidacao viva no estado ao vivo ({marca}) sobre md5 {md5[:8]}")
                return achados
    return achados

def recusa_selo_master_viva(md5, caminho_estado_selo=None):
    """COB-3951 (VA-2026-12-25-005, ordem29 postada apos RECUSA r644):
    trava dura do gateway — RECUSA fundamentada do Selo Master sobre o
    md5 EXATO, registrada em automacoes/selo/estado.json
    (recusas_fundamentadas), bloqueia a subida com liberado=false ate
    re-carimbagem completa em md5 NOVO. A recusa so deixa de vigorar se
    houver assinatura do Selo POSTERIOR a ela, no mesmo md5, com status
    nao-anulado (assinatura apocrifa/anulada, ex. a entrada das 14:46
    anulada na rodada 645, NAO levanta a recusa). Fail-closed: estado
    do Selo ilegivel = bloqueia nomeando."""
    import os as _os
    if not md5:
        return []
    caminho = (caminho_estado_selo
               or _os.path.expanduser("~/workspace/automacoes/selo/estado.json"))
    try:
        estado_s = json.load(open(caminho, encoding="utf-8"))
    except Exception:
        return [f"recusa_selo_master: estado do Selo ilegivel ({caminho}) "
                "— fail-closed, sem conferir recusa nao sobe (COB-3951)"]
    recusas = [r for r in (estado_s.get("recusas_fundamentadas") or [])
               if isinstance(r, dict) and r.get("md5") == md5]
    if not recusas:
        return []
    ultima_recusa = max(str(r.get("em") or "") for r in recusas)
    for a in (estado_s.get("assinaturas") or []):
        if not isinstance(a, dict) or a.get("md5") != md5:
            continue
        status = str(a.get("status") or "").upper()
        if "ANULAD" in status:
            continue
        if str(a.get("registrado_em") or "") > ultima_recusa:
            return []  # assinatura valida posterior supersede a recusa
    ids = ", ".join(str(r.get("id")) for r in recusas)
    return [f"recusa_selo_master vigente sobre o md5 exato ({ids}): "
            "RECUSA do Selo = trava dura, liberado=false ate "
            "re-carimbagem completa em md5 novo (COB-3951)"]

def validar_no_ato_da_subida(reg, caminho_estado):
    resultado = validar(reg)
    faltas = list(resultado["bloqueios"])
    faltas += recusa_selo_master_viva(reg.get("md5"))
    faltas += veredito_100(reg)
    faltas += veredito_2_0(reg)
    faltas += sistema_inveja(reg)
    faltas += governo(reg)
    faltas_esc, aplicadas = travas_escalonadas(reg, caminho_estado)
    faltas += faltas_esc
    # Dez subportoes por portao (dono Hiago, 2026-12-19 07:00 -03):
    # 10 selos de subportao + 11o que libera, em cada portao exigido,
    # mesmo md5. Barrado volta p/ correcao; operacao nao para.
    try:
        from portoes_dez import validar_portoes_dez
    except ImportError:
        import importlib.util as _ilu2
        _spec2 = _ilu2.spec_from_file_location(
            "portoes_dez", os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                        "portoes_dez.py"))
        _mod2 = _ilu2.module_from_spec(_spec2); _spec2.loader.exec_module(_mod2)
        validar_portoes_dez = _mod2.validar_portoes_dez
    exigidos_dez = SELOS_CANAL + (SELOS_SHOP if reg.get("tipo") == "shop" else [])
    faltas_dez, retornos_dez, resumo_dez = validar_portoes_dez(reg, exigidos_dez)
    faltas += faltas_dez
    # Abertura-gancho (dono 2026-12-19 09:46): premissa+consequência+pergunta
    # aberta nos 3s, título e primeira frase; sem prova no mesmo md5 bloqueia.
    ag = reg.get("abertura_gancho") or {}
    if not ag.get("liberado") or ag.get("md5") != reg.get("md5"):
        faltas.append("abertura_gancho: sem prova liberada premissa+consequência+pergunta aberta 0-3s no mesmo md5 (gancho.py)")
    # Camera-drone (dono 2026-12-19 09:56-10:02): trajetoria completa com
    # progressao, sem retorno/loop de imagem, em todos os videos onde se
    # aplica; sem prova liberada no mesmo md5 bloqueia (camera_drone.py).
    cd = reg.get("camera_drone") or {}
    if cd.get("nao_aplica"):
        if not str(cd.get("motivo") or "").strip() or not str(cd.get("conferente") or "").strip():
            faltas.append("camera_drone: nao_aplica sem motivo+conferente nomeados")
    elif not cd.get("liberado") or cd.get("md5") != reg.get("md5"):
        faltas.append("camera_drone: sem prova liberada de trajetoria continua sem retorno/loop no mesmo md5 (camera_drone.py plano+video)")
    # Prioridade canais brasileiros (dono Hiago, 2026-12-25 07:48-07:54):
    # canal estrangeiro (es/en) esta DE LADO — sem producao nem postagem.
    # Registro em canais-estrangeiros-de-lado.json; canal_id do registro
    # na lista = bloqueia no ato da subida.
    if reg.get("tipo") != "shop":
        try:
            _ce = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "canais-estrangeiros-de-lado.json"), encoding="utf-8"))
            _ids = {c.get("canal_id") for c in _ce.get("canais", [])}
            _canal_txt = json.dumps({k: reg.get(k) for k in ("canal_id", "canal", "canal_destino")}, ensure_ascii=False)
            if reg.get("canal_id") in _ids or any(i and i in _canal_txt for i in _ids):
                faltas.append("canal_estrangeiro_de_lado: canal em lingua estrangeira fora de operacao (ordem do dono 2026-12-25) — producao/postagem so em canais brasileiros")
        except Exception as _e3:
            faltas.append(f"canal_estrangeiro_de_lado: registro de canais nao conferido ({_e3})")
    # Anti-duplicado de CANAL (dono Hiago, 2026-12-25 07:48; caso ordem 8
    # v7 duplicada no Palabra): antes de QUALQUER upload, conferir os
    # titulos ja publicados NO CANAL de destino (snapshot <=24h), nao so
    # a fila. Reexecuta trava_antiduplicado_canal.py no ato da subida
    # sobre o manifesto declarado em reg["anti_duplicado_canal"].
    # Sem campo = bloqueia (fail-closed, mesmo padrao dos demais).
    if reg.get("tipo") != "shop":
        adc = reg.get("anti_duplicado_canal") or {}
        if not adc.get("manifesto"):
            faltas.append("anti_duplicado_canal: sem manifesto da trava (trava_antiduplicado_canal.py) — conferir titulos publicados NO CANAL antes de subir")
        else:
            try:
                import subprocess as _sp2
                _p2 = _sp2.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "trava_antiduplicado_canal.py"), adc["manifesto"]], capture_output=True, text=True, timeout=60)
                _r2 = json.loads(_p2.stdout or "{}")
                if not _r2.get("liberado"):
                    faltas.append("anti_duplicado_canal: " + "; ".join(_r2.get("bloqueios") or ["duplicado no canal"]))
            except Exception as _e2:
                faltas.append(f"anti_duplicado_canal: trava nao executou ({_e2})")
    # Audio em camadas (dono Hiago, 2026-12-20, defeito Fica Esperto Pix
    # v2: soou simples/de uma camada so apesar de cama.wav, narracao
    # atempo 1.24): video narrado sem prova de camadas bloqueia ANTES do
    # selo. Nao aceita carimbo: reexecuta validador_audio_camadas.py no
    # ato da subida sobre mp4+manifest declarados em reg["audio_camadas"]
    # e confere o md5 medido contra o md5 do registro. Sem campo =
    # bloqueia (fail-closed, mesmo padrao de abertura_gancho/camera_drone);
    # nao_aplica so com motivo+conferente e declaracao sem narracao, e
    # nunca se o registro declara narrado.
    faltas_audio = []
    ac = reg.get("audio_camadas") or {}
    if reg.get("tipo") != "shop":
        if ac.get("nao_aplica"):
            if reg.get("narrado") or not ac.get("sem_narracao") or \
                    not str(ac.get("motivo") or "").strip() or \
                    not str(ac.get("conferente") or "").strip():
                faltas_audio.append(
                    "audio_camadas: nao_aplica invalido (exige sem_narracao "
                    "+ motivo + conferente, e registro nao-narrado)")
        elif not ac.get("mp4") or not ac.get("manifest"):
            faltas_audio.append(
                "audio_camadas: sem mp4+manifest de producao no registro "
                "(camada nao se prova do mix final; validador_audio_camadas.py)")
        else:
            try:
                from validador_audio_camadas import validar_audio_camadas
            except ImportError:
                import importlib.util as _ilu4
                _spec4 = _ilu4.spec_from_file_location(
                    "validador_audio_camadas",
                    os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                 "validador_audio_camadas.py"))
                _mod4 = _ilu4.module_from_spec(_spec4)
                _spec4.loader.exec_module(_mod4)
                validar_audio_camadas = _mod4.validar_audio_camadas
            _ra = validar_audio_camadas(
                os.path.expanduser(str(ac["mp4"])),
                os.path.expanduser(str(ac["manifest"])))
            if (_ra.get("medidas") or {}).get("md5") != reg.get("md5"):
                faltas_audio.append(
                    "audio_camadas: md5 medido do mp4 difere do md5 do "
                    "registro (prova de outro arquivo nao libera)")
            faltas_audio += [f"audio_camadas: {b}" for b in _ra["bloqueios"]]
    faltas += faltas_audio
    # Validador-antes-publicar + anti-rascunho-paralelo (COB-909,
    # VA-2026-12-19-004 ordem10: publicado 13:07:44, selos 13:08:12,
    # validador liberado 13:09:19). Fail-closed: sem ato_publicacao
    # (reserva antes do upload + busca/reconciliacao de rascunho antes
    # de publicar + publicacao nao iniciada) nao libera; a saida carrega
    # validado_em, que deve ser persistido ANTES do clique publicar e
    # conferido depois por conferir_temporal (validado < inicio).
    try:
        from trava_validador_antes_publicar import validar_antes_publicar
    except ImportError:
        import importlib.util as _ilu3
        _spec3 = _ilu3.spec_from_file_location(
            "trava_validador_antes_publicar",
            os.path.join(os.path.dirname(os.path.abspath(__file__)),
                         "trava_validador_antes_publicar.py"))
        _mod3 = _ilu3.module_from_spec(_spec3); _spec3.loader.exec_module(_mod3)
        validar_antes_publicar = _mod3.validar_antes_publicar
    faltas_temporais = validar_antes_publicar(reg)
    faltas += faltas_temporais
    # VA-010 antes do upload (COB-924): carimbo de embalagem da Manchete
    # cruzado com o estado oficial dela, antes do inicio do upload.
    faltas_va010 = va010_embalagem(reg) if reg.get("tipo") != "shop" else []
    faltas += faltas_va010
    # VA-005 Portao 4 (COB-495): Selo de Design do Traco cruzado com o
    # estado oficial dele; registro sem campo va005 bloqueia nomeando.
    faltas_va005 = va005_design(reg) if reg.get("tipo") != "shop" else []
    faltas += faltas_va005
    faltas += invalidacoes_vivas_no_estado(reg.get("md5"), caminho_estado)
    # reassinatura/upload2 sobre md5 invalidado = ressurreicao proibida
    selos_txt = json.dumps(reg.get("selos") or {}, ensure_ascii=False).lower()
    if ("upload2" in selos_txt or "reassinad" in selos_txt) and faltas:
        faltas.append("selo ressuscitado por reassinatura/upload2 sobre md5 invalidado: proibido subir")
    tipos = sorted({classificar_defeito(f) for f in faltas
                    if not f.startswith("trava nivel")})
    rompimentos = _registrar_rompimentos(caminho_estado, reg.get("md5"), tipos) if faltas else {}
    # EXECUCAO FORCADA do governo: erro provado com responsavel nomeado no
    # registro = multa automatica em Polen debitada na hora (dedupe
    # md5+tipo, reincidencia dobra, multa paga o substituto). Nao depende
    # de robo obedecer por vontade. So roda com reg["responsavel"] e
    # reg["multa_automatica"]=True, pra validacao de teste nao debitar.
    multas = []
    if faltas and reg.get("responsavel") and reg.get("multa_automatica"):
        import importlib.util as _ilu, os as _os
        _spec = _ilu.spec_from_file_location(
            "governo", _os.path.expanduser(
                "~/workspace/automacoes/governo/governo.py"))
        _gov = _ilu.module_from_spec(_spec); _spec.loader.exec_module(_gov)
        for tipo in tipos:
            multas.append(_gov.multar(
                reg["responsavel"], tipo, reg.get("md5"),
                "erro provado no ato da subida: " + "; ".join(
                    f for f in faltas if classificar_defeito(f) == tipo)[:300],
                reg.get("substituto") or "reserva-substituto-nivel-maior"))
    from datetime import datetime as _dt, timezone as _tz, timedelta as _td
    return {"liberado": not faltas, "bloqueios": faltas,
            "validado_em": _dt.now(_tz(_td(hours=-3))).isoformat(),
            "trava_validador_antes_publicar": {
                "bloqueios": faltas_temporais,
                "regra": "persistir esta saida ANTES de publicar; pos: "
                         "conferir_temporal exige validado_em < inicio"},
            "va010_embalagem": {
                "bloqueios": faltas_va010,
                "regra": "VA-010 da Manchete cruzado com "
                         "automacoes/manchete/estado.json carimbos_embalagem "
                         "antes do upload; sem carimbo retroativo (COB-924)"},
            "va005_design": {
                "bloqueios": faltas_va005,
                "regra": "VA-005 Selo de Design do Traco (Portao 4) "
                         "cruzado com automacoes/traco/estado.json "
                         "carimbos_selo_de_design, mesmo md5, assinante "
                         "Traco; registro sem campo va005 bloqueia (COB-495)"},
            "audio_camadas": {
                "bloqueios": faltas_audio,
                "regra": "reexecuta validador_audio_camadas.py (mp4+manifest "
                         "do registro) no ato da subida; atempo>1, camada "
                         "simples, cama inaudivel ou sem sfx/ambiencia "
                         "exigido bloqueia antes do selo"},
            "md5": reg.get("md5"), "tipo": reg.get("tipo", "canal"),
            "ato_da_subida": True, "estado_conferido": caminho_estado,
            "trava_escalonada": aplicadas, "rompimentos_registrados": rompimentos,
            "dez_subportoes": {"resumo_quantitativo": resumo_dez,
                               "retornos_correcao": retornos_dez,
                               "operacao_continua": True},
            "multas_governo": multas}
