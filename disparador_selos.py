#!/usr/bin/env python3
"""Disparador instantâneo de selos (ordem do dono Hiago, 2026-12-19 ~06:51;
correção estrutural 2026-12-20 17:35, diagnóstico gargalo ordem18 v7).

Regra: rápido é COMEÇAR a verificação na hora em que o candidato fica
pronto — nunca pular qualidade, nunca esperar cadência/horário.

Correção 2026-12-20 (DIAGNOSTICO-GARGALO-1732.md): o disparador antigo só
gravava disparos-selos.json e NÃO acordava ninguém — grep do md5 nas caixas
do Correio = 0 cartas, donos só recusavam em cadência. Agora, ao disparar,
deposita CARTA URGENTE na caixa do Correio de cada dono
(~/workspace/automacoes/correio/caixas/<caixa>.json), uma por etapa,
respeitando o formato existente da caixa (list ou dict com "cartas"),
escrita atômica (tmp + os.replace, com flock) e idempotente por
md5+etapa (chave_idempotencia "disparo-selos:<md5>:<etapa>").

A cadeia cobre TUDO que o validador exige (protocolo_selos.py +
trava_validador_antes_publicar.py): os 14 selos do canal + blocos
veredito_100, veredito_2_0, comparacao_inveja, governo, abertura_gancho,
camera_drone e ato_publicacao. Cada dono de selo também deve os dez
subportões + 11º selo do seu portão (portoes_dez.py) — consta na carta.

Idempotente por md5: mesmo md5 já disparado não duplica disparo NEM carta;
mas re-disparar um md5 antigo DEPOSITA as cartas que faltarem (era o buraco
da ordem18 v7: disparado 16:23, zero carta). Md5 novo = disparo novo e
carimbagem zerada. Nenhum selo é emitido aqui: quem carimba são os donos
independentes; o registro completo é montado por montador_registro.py.

Uso:
  disparador_selos.py <candidato.mp4> [ordem]
"""
import fcntl, hashlib, json, os, sys, tempfile
from datetime import datetime, timezone, timedelta

BASE = os.path.dirname(os.path.abspath(__file__))
REGISTRO = os.path.join(BASE, "disparos-selos.json")
CAIXAS_PADRAO = os.path.expanduser("~/workspace/automacoes/correio/caixas")
TZ = timezone(timedelta(hours=-3))

# (etapa = chave no registro do validador, dono, caixa do Correio)
CADEIA = [
    ("quintuplos", "Selos-Linguagem (quíntuplos)", "selos-linguagem"),
    ("va005", "Traço (Selo de Design VA-005, Portão 4)", "traco"),
    ("va007", "Forja (VA-007 identidade/imagem)", "forja"),
    ("va008", "Timbre (VA-008 áudio)", "timbre"),
    ("va009", "Letra (VA-009 roteiro)", "letra"),
    ("va010", "Manchete (VA-010 embalagem/kit)", "manchete"),
    ("p57", "Fechamento-Portões (P57, 8 portões)", "fechamento"),
    ("coerencia_movimento_id", "Fechamento-Coerência (movimento/ID)", "fechamento"),
    ("filtro_final", "Veredito (assiste inteiro em movimento)", "veredito"),
    ("selo_master", "Selo Master (nunca o uploader)", "selo"),
    ("selo_ia", "Upload separado, no ato da subida (selo de IA)", "fechamento"),
    ("anti_duplicado", "Upload separado, no ato da subida (anti-duplicado)", "fechamento"),
    ("pre_voo_conta", "Upload separado, no ato da subida (pré-voo de conta)", "fechamento"),
    ("veredito_confirmacao", "Veredito (confirmação final)", "veredito"),
    ("veredito_100", "Veredito (certeza 100%)", "veredito"),
    ("veredito_2_0", "Veredito 2.0 (acima do Veredito, nunca o uploader)", "veredito-2-0"),
    ("comparacao_inveja", "Veredito (Sistema Inveja: comparação com referencial superior)", "veredito"),
    ("governo", "Norma/fiscal (Sistema Governo: separação de poderes + fiscalização)", "norma"),
    ("abertura_gancho", "Abertura-Gancho (premissa+consequência+pergunta 0-3s)", "abertura-gancho"),
    ("camera_drone", "Fechamento (câmera-drone: trajetória sem retorno/loop)", "fechamento"),
    ("ato_publicacao", "Upload separado (reserva de idempotência + busca de rascunho antes de publicar)", "fechamento"),
]
SELOS = [e for e, _, _ in CADEIA[:14]]


def md5_de(caminho):
    h = hashlib.md5()
    with open(caminho, "rb") as f:
        for bloco in iter(lambda: f.read(1 << 20), b""):
            h.update(bloco)
    return h.hexdigest()


def _gravar_atomico(caminho, dados):
    diretorio = os.path.dirname(os.path.abspath(caminho))
    os.makedirs(diretorio, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=diretorio, suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(dados, f, ensure_ascii=False, indent=1)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, caminho)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise


def _ler_registro(registro):
    if os.path.exists(registro):
        with open(registro, encoding="utf-8") as f:
            return json.load(f)
    return {"disparos": []}


def _carta(etapa, dono, caixa, md5, arquivo, ordem, agora):
    chave = f"disparo-selos:{md5}:{etapa}"
    quando = agora.isoformat()
    assunto = f"URGENTE selos {etapa} md5 {md5[:8]} — carimbar ou negar com prova AGORA"
    texto = (
        f"{dono}: candidato pronto, verificação disparada na hora (sem esperar cadência). "
        f"Etapa sua: {etapa}. Md5 exato: {md5}. Arquivo: {arquivo}."
        + (f" Ordem: {ordem}." if ordem is not None else "")
        + " Confira de verdade e registre seu carimbo (ou negativa com prova) neste md5 exato, "
          "com evidencia, carimbo_id, dono e timestamp, em fonte JSON que o montador único "
          "(automacoes/fechamento/montador_registro.py) possa ler."
    )
    if etapa in SELOS:
        texto += (f" Inclua também portoes.{etapa}: os dez subselos do catálogo "
                  "(portoes_dez.py, dez donos distintos, resultado_medido e evidência em cada um) "
                  "e o selo_11 liberador (dono distinto dos dez, quantitativo 10/10).")
    if etapa in ("va005", "p57"):
        texto += (f" TRAVA ANTI-HUMANOIDE (ordem do dono, 2026-12-23, fail-closed): inclua também "
                  f"portoes.{etapa}.trava_anti_humanoide aprovado com evidência e resultado_medido "
                  "neste md5 — conferência expressa: humanoide presente OU estética fora da estética "
                  "travada do canal = REPROVA. A régua é a folha/molde canônico do canal no Cérebro, "
                  "NUNCA a âncora do pacote de produção. Sem este item, o portão NÃO libera (portoes_dez.py).")
    if etapa in ("selo_ia", "anti_duplicado", "pre_voo_conta", "ato_publicacao"):
        texto += (" Etapa do ato da subida, pelo uploader separado: só carimbar no ato, "
                  "com prova ao vivo; validador exit 0 antes de publicar.")
    texto += " Sem carimbo seu com evidência neste md5, o registro fica incompleto e nada sobe."
    # Campos nos dois estilos que as caixas já usam (remetente/texto e de/corpo).
    return {
        "remetente": "disparador_selos (candidato pronto, ativação por demanda)",
        "de": "disparador_selos",
        "destinatario": caixa,
        "para": caixa,
        "data": quando,
        "em": quando,
        "assunto": assunto,
        "texto": texto,
        "corpo": texto,
        "tipo": "disparo_selos_urgente",
        "urgente": True,
        "etapa": etapa,
        "dono": dono,
        "md5": md5,
        "ordem": ordem,
        "arquivo": arquivo,
        "chave": chave,
        "chave_idempotencia": chave,
    }


def depositar_carta(caixas_dir, etapa, dono, caixa, md5, arquivo, ordem, agora):
    """Deposita a carta urgente na caixa do dono. Idempotente por md5+etapa.
    Respeita o formato existente: list, ou dict com 'cartas' (demais chaves
    preservadas). Caixa inexistente nasce como list. Caixa ilegível NÃO é
    sobrescrita: devolve status 'erro' (fail-closed, tentar de novo depois).
    """
    caminho = os.path.join(caixas_dir, f"{caixa}.json")
    chave = f"disparo-selos:{md5}:{etapa}"
    os.makedirs(caixas_dir, exist_ok=True)
    lock_fd = os.open(caminho + ".lock", os.O_CREAT | os.O_RDWR, 0o664)
    try:
        fcntl.flock(lock_fd, fcntl.LOCK_EX)
        if os.path.exists(caminho):
            try:
                with open(caminho, encoding="utf-8") as f:
                    dados = json.load(f)
            except Exception as e:
                return {"etapa": etapa, "caixa": caixa, "status": "erro",
                        "erro": f"caixa ilegível, não sobrescrita: {e}"}
        else:
            dados = []
        if isinstance(dados, list):
            cartas = dados
        elif isinstance(dados, dict):
            cartas = dados.get("cartas")
            if cartas is None:
                cartas = dados["cartas"] = []
            if not isinstance(cartas, list):
                return {"etapa": etapa, "caixa": caixa, "status": "erro",
                        "erro": "caixa dict sem 'cartas' em lista, não sobrescrita"}
        else:
            return {"etapa": etapa, "caixa": caixa, "status": "erro",
                    "erro": f"formato de caixa inesperado ({type(dados).__name__}), não sobrescrita"}
        for c in cartas:
            if isinstance(c, dict) and (
                    c.get("chave_idempotencia") == chave or c.get("chave") == chave
                    or (c.get("md5") == md5 and c.get("etapa") == etapa)):
                return {"etapa": etapa, "caixa": caixa, "status": "ja_existia"}
        cartas.append(_carta(etapa, dono, caixa, md5, arquivo, ordem, agora))
        _gravar_atomico(caminho, dados)
        return {"etapa": etapa, "caixa": caixa, "status": "depositada"}
    finally:
        fcntl.flock(lock_fd, fcntl.LOCK_UN)
        os.close(lock_fd)


def disparar(caminho, ordem=None, registro=REGISTRO, agora=None, caixas_dir=None):
    """Dispara a cadeia de selos AGORA para o candidato pronto e deposita a
    carta urgente na caixa de cada dono.

    caixas_dir: padrão é o Correio real quando o registro é o padrão; com
    registro customizado (teste/sandbox) as cartas vão para
    <pasta do registro>/caixas-correio, para teste nunca poluir caixa real.
    Passe caixas_dir explicitamente para forçar outro destino.
    """
    if not os.path.isfile(caminho):
        raise FileNotFoundError(f"candidato não existe: {caminho}")
    agora = agora or datetime.now(TZ)
    md5 = md5_de(caminho)
    arquivo = os.path.abspath(caminho)
    if caixas_dir is None:
        caixas_dir = (CAIXAS_PADRAO if os.path.abspath(registro) == os.path.abspath(REGISTRO)
                      else os.path.join(os.path.dirname(os.path.abspath(registro)),
                                        "caixas-correio"))
    dados = _ler_registro(registro)
    disparo = next((d for d in dados["disparos"] if d.get("md5") == md5), None)
    duplicado = disparo is not None
    if not duplicado:
        disparo = {
            "id": f"DISPARO-SELOS-{md5[:8]}",
            "ordem": ordem,
            "arquivo": arquivo,
            "md5": md5,
            "bytes": os.path.getsize(caminho),
            "disparado_em": agora.isoformat(),
            "gatilho": "candidato_pronto_instantaneo",
            "espera_cadencia": False,
            "pula_qualidade": False,
            "cadeia": [
                {"etapa": e, "dono": dono, "caixa": caixa, "status": "disparado_agora"}
                for e, dono, caixa in CADEIA
            ],
        }
        dados["disparos"].append(disparo)
    # Carta em toda chamada (idempotente): re-disparo de md5 antigo deposita
    # só as que faltam — fecha o buraco "disparado mas ninguém acordado".
    cartas = [depositar_carta(caixas_dir, e, dono, caixa, md5, arquivo,
                              ordem if ordem is not None else disparo.get("ordem"), agora)
              for e, dono, caixa in CADEIA]
    disparo["cartas"] = cartas
    disparo["cartas_depositadas_em"] = agora.isoformat()
    _gravar_atomico(registro, dados)
    return {**disparo, "duplicado": duplicado}


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(2)
    caminho = sys.argv[1]
    ordem = sys.argv[2] if len(sys.argv) > 2 else None
    try:
        ordem = int(ordem)
    except (TypeError, ValueError):
        pass
    print(json.dumps(disparar(caminho, ordem), ensure_ascii=False, indent=1))
