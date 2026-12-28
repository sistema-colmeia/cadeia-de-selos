#!/usr/bin/env python3
"""Dez subportoes por portao maior (dono Hiago, 2026-12-19 07:00 -03).

Regra: para passar do portao maior, o candidato prova para DEZ
subportoes (fatores decompostos do dominio), recebe 10 selos de
subportao e so entao o 11o selo, que libera passar pelo portao.
So com o quantitativo completo (10/10 + 11o, em cada portao exigido,
no mesmo md5) o candidato passa no final.

Barrado NAO para a operacao: o item volta para correcao com os
subportoes reprovados nomeados e a fila segue com o proximo item.
Fail-closed: ausencia, duvida, dono repetido, produtor/uploader
conferindo o proprio, md5 divergente ou 11o sem 10/10 = bloqueado.

Formato no registro:
  "portoes": {
    "<portao>": {
      "subselos": {"<fator_id>": {status, md5, evidencia, carimbo_id,
                                   dono, timestamp, resultado_medido}},
      "selo_11":  {status, md5, evidencia, carimbo_id, dono, timestamp,
                   quantitativo: "10/10"}
    }
  }
Os 10 donos dos subselos de um portao sao distintos entre si (provar
para dez, nao dez vezes para o mesmo); o dono do 11o e distinto dos
dez, do produtor e do uploader.
Carta: cerebro/DEZ-SUBPORTOES-POR-PORTAO.md (dois cerebros).

TRAVA ANTI-HUMANOIDE (ordem do dono, 2026-12-23 ~15:40, caso ordem 27 v5):
nos portoes va005 (Traco) e p57 (Fechamento-Portoes), alem dos 10 subselos
+ 11o, o registro exige o item bloqueante
  "trava_anti_humanoide": {status, md5, evidencia, resultado_medido,
                           carimbo_id, dono, timestamp}
aprovado no mesmo md5, conferindo: HUMANOIDE PRESENTE OU ESTETICA FORA DA
ESTETICA TRAVADA DO CANAL = REPROVA. A regua e a estetica canonica travada
do canal (folha/molde do canal no Cerebro), NUNCA a ancora de um pacote de
producao. Sem o item aprovado com evidencia, o portao NAO libera
(fail-closed), valendo pra Psicologia Canina e pra TODA a fila.
"""
import json, sys

VALIDOS = {"aprovado", "valido", "confirmado", "emitido", "ok"}

# TRAVA ANTI-HUMANOIDE (ordem do dono, 2026-12-23 ~15:40): portoes que
# exigem o item bloqueante trava_anti_humanoide aprovado no mesmo md5,
# alem dos 10 subselos + 11o. Regua = estetica travada do canal.
TRAVA_PORTOES = {"va005", "p57"}
TRAVA_CRITERIO = ("humanoide presente OU estetica fora da estetica travada "
                  "do canal = REPROVA; julgamento contra a folha/molde "
                  "canonico do canal, nunca contra ancora de pacote")

# Cada portao maior -> 10 fatores. (id, nome, criterio/prova exigida)
CATALOGO = {
"quintuplos": [
 ("linguagem", "Linguagem", "texto/legenda na lingua do canal, sem troca de lingua"),
 ("ortografia", "Ortografia e gramatica", "sem erro ortografico/gramatical visivel"),
 ("termos_proibidos", "Termos proibidos", "nenhum termo proibido do canal/plataforma"),
 ("hashtags", "Hashtags", "maximo 5, pertinentes, sem spam"),
 ("titulo", "Titulo", "titulo casa com o conteudo, sem clickbait falso"),
 ("descricao", "Descricao", "descricao completa e verdadeira"),
 ("cta", "Chamada para acao", "CTA presente e coerente com o canal"),
 ("publico", "Publico-alvo", "linguagem e tema casam com o publico do canal"),
 ("consistencia_texto", "Consistencia textual", "titulo/descricao/legenda nao se contradizem"),
 ("revisao_independente", "Revisao independente", "segunda leitura por quem nao escreveu"),
],
"va005": [  # traco / selo de design, Portao 4 (COB-495: faltava no registro)
 ("folha_conferida", "Folha de design conferida", "design conferido contra a folha travada/molde do canal, pendencia declarada sem invencao"),
 ("identidade_design", "Identidade do personagem", "personagem-ancora identico ao molde, sem deriva de rosto/roupa"),
 ("estilo_molde", "Estilo do molde", "estetica travada do canal (folha/molde canonico), sem deriva realista/fotorrealista e sem humanoide; ancora de pacote NAO e regua"),
 ("paleta_identidade", "Paleta e identidade do canal", "cores/identidade visual do canal consistentes quadro a quadro"),
 ("cenario_design", "Cenario de design", "cenarios coerentes com a folha, sem objeto inventado fora do molde"),
 ("capa_design", "Design da capa", "capa dentro da folha: personagem, texto e promessa coerentes"),
 ("tipografia_overlay", "Tipografia/overlay", "texto overlay legivel, fonte/posicao do molde, sem cobrir rosto"),
 ("area_segura", "Area segura", "texto essencial dentro da area segura medida no arquivo"),
 ("moldes_de_erro_ausentes", "Moldes de erro ausentes", "moldes de erro conhecidos conferidos ausentes (olho realista, clone, foco errado)"),
 ("carimbo_traco_estado", "Carimbo do Traco no estado", "carimbo VA-005 APROVADO em automacoes/traco/estado.json, registrado_por=Traco, mesmo md5"),
],
"va007": [  # forja / imagem / identidade visual
 ("identidade_personagem", "Identidade do personagem", "mesmo personagem do molde, sem deriva"),
 ("idade_aparente", "Idade aparente", "idade do personagem casa com o papel (adulto nao vira crianca)"),
 ("anatomia", "Anatomia", "sem membro extra/faltando, mao/rosto integros"),
 ("olhos_rosto", "Olhos e rosto", "olho de ponto do molde, sem olho realista/faltando"),
 ("estilo_unico", "Estilo unico", "mesma estetica/textura em todas as cenas"),
 ("cenario", "Cenario", "cenario coerente, sem objeto inventado proibido"),
 ("sem_clone", "Sem clone", "nenhum personagem duplicado/clonado em cena"),
 ("enquadramento", "Enquadramento", "sem crop que apaga personagem ou corta rosto"),
 ("resolucao", "Resolucao/nitidez", "full HD do molde, sem borrao de upscale"),
 ("referencia_comparada", "Comparacao com referencia", "lado a lado com a referencia do molde aprovado"),
],
"va008": [  # timbre / audio -- exemplo do dono
 ("fator_todo_audio", "Fator de todo o audio", "medicao completa do audio final pos-AAC, nao amostra"),
 ("naturalidade", "Naturalidade", "expressao entendida sem precisar pensar (definicao do dono)"),
 ("diccao", "Diccao palavra por palavra", "transcricao confere palavra por palavra (WER na regua)"),
 ("ritmo_pausas", "Ritmo e pausas", "ppm na regua do canal, pausa natural, abertura forte"),
 ("entonacao_emocao", "Entonacao e emocao (atuacao)", "sentimento da cena na voz, arco de energia"),
 ("voz_nativa_personagem", "Voz nativa e do personagem", "lingua nativa verificada, timbre casa com o personagem"),
 ("loudness_truepeak", "Volume (LUFS/true peak)", "master na regua, TP abaixo do teto, sem estouro"),
 ("sem_chiado", "Sem chiado/ruido", "sem chiado, agudo de clone nem ruido de microfone"),
 ("fundo_ducking", "Fundo musical e ducking", "fundo presente, cama abaixo da voz na regua"),
 ("sincronia", "Sincronia audio x cena/legenda", "audio completo, video corta nas batidas, legenda em tempo"),
],
"va009": [  # letra / roteiro
 ("historia_completa", "Historia completa", "comeco, meio e fim; episodio inteiro, sem esticar"),
 ("gancho_abertura", "Gancho de abertura", "climax/beneficio nos primeiros 3 segundos"),
 ("segundo_gancho", "Segundo gancho", "retencao renovada apos a abertura"),
 ("dialogo_cenas", "Dialogo em toda cena", "nenhuma cena muda/sem funcao narrativa"),
 ("mapa_planos", "Mapa de planos", "mapa igual ao renderizado, cena por cena"),
 ("coerencia_narrativa", "Coerencia narrativa", "causa e efeito sem furo nem contradicao"),
 ("elenco_papeis", "Elenco e papeis", "personagens certos nos papeis certos, troca de elenco"),
 ("quarta_parede", "Quarta parede/CTA interno", "momento de conexao no tempo do molde"),
 ("duracao_alvo", "Duracao alvo", "duracao na regua do canal, sem metade curta"),
 ("originalidade", "Originalidade", "sem copia de historia alheia; pauta propria"),
],
"va010": [  # manchete / embalagem (COB-924: faltava no validador)
 ("titulo_formula", "Titulo pela formula", "cena + contradicao + resposta escondida, sem prometer o que o video nao entrega"),
 ("titulo_catalogo", "Catalogo do canal", "titulo sem repeticao/colisao com o catalogo do canal"),
 ("descricao_plataforma", "Descricao por plataforma", "descricao propria da plataforma, nunca copiada de outra"),
 ("hashtags_regra", "Hashtags na regra", "maximo 5, pertinentes, sem spam"),
 ("sem_bait", "Sem engagement bait", "sem 'comenta AMEN/compartilha' nem bait na legenda"),
 ("declaracao_ia_kit", "Declaracao de IA no kit", "IA declarada no texto onde a plataforma pede"),
 ("casamento_titulo_capa", "Casamento titulo x capa", "titulo e capa contam a mesma promessa"),
 ("kit_caixa_unica", "Kit em caixa unica", "titulo+descricao+hashtags juntos, uma caixa por video"),
 ("carimbo_manchete", "Carimbo da Manchete", "carimbo VA-010 no estado oficial da Manchete, registrado_por=Manchete"),
 ("antes_do_upload", "Antes do upload", "carimbo conferido antes do inicio do upload, sem retroativo"),
],
"p57": [  # portoes de qualidade/movimento
 ("movimento_real", "Movimento real", "animacao de verdade, nao foto parada com zoom"),
 ("sem_loop", "Sem loop/reuso", "nenhuma acao reciclada ou trecho reutilizado"),
 ("sem_freeze_black", "Sem freeze/black", "freeze e black medidos = 0 fora de pose intencional"),
 ("fluidez_fps", "Fluidez", "fps estavel, sem travamento visual"),
 ("sem_danca_idle", "Sem danca idle", "personagem nao danca/balanca sem motivo"),
 ("escala_estavel", "Escala estavel", "sem salto de escala/tamanho entre cortes"),
 ("camera_variada", "Camera variada", "planos variados, nao quadro unico falando"),
 ("legenda_legivel", "Legenda legivel", "legenda grande, CPS na regua, nao miuda no topo"),
 ("barra_progresso", "Barra de progresso", "presente e correta quando o molde exige"),
 ("assistido_inteiro", "Assistido inteiro em movimento", "conferente assistiu do comeco ao fim, nao so contato"),
],
"coerencia_movimento_id": [
 ("carimbo_id_movimento", "Carimbo ID em movimento", "ID do candidato conferido em movimento, com zoom no olho"),
 ("identidade_entre_cenas", "Identidade entre cenas", "mesmo personagem/roupa/cenario logico entre cenas"),
 ("continuidade_acao", "Continuidade da acao", "acao continua sem salto impossivel"),
 ("sem_t_pose", "Sem T-pose/braco rigido", "pose natural, sem braco rigido em T correndo"),
 ("expressao_corporal", "Expressao corporal", "gesto casa com a emocao narrada"),
 ("sombra_rosto", "Sombra/luz no rosto", "nenhuma sombra cortando/dividindo o rosto"),
 ("cortes_bruscos", "Cortes", "sem corte brusco que quebra a cena"),
 ("personagem_presente", "Personagem presente", "quem a narracao cita esta em cena"),
 ("visual_mostra_narracao", "Visual mostra a narracao", "imagem mostra o que a voz diz, na hora que diz"),
 ("contato_denso", "Contato denso conferido", "contato 4fps + zoom conferido, nao so 2fps por cima"),
],
"filtro_final": [
 ("defeito_grande", "Defeito grande visivel", "nenhum defeito grande; micro-erro ignorado pela regua"),
 ("comparacao_viral", "Comparacao com viral", "metrica contra referencia viral do nicho, sem copiar"),
 ("retencao_estimada", "Retencao", "abertura/ritmo sustentam o teste de entrega"),
 ("capa_kit", "Capa e kit", "capa de pico de emocao + kit completo do canal"),
 ("md5_final", "Arquivo final", "conferencia sobre o MP4 final, md5 exato"),
 ("duracao_formato", "Formato", "vertical 9:16 e duracao do canal conferidos"),
 ("audio_final", "Audio no arquivo final", "loudness/voz medidos no MP4 final pos-AAC"),
 ("legenda_final", "Legenda no arquivo final", "legenda queimada presente e sincronizada"),
 ("sem_marca_agua", "Sem marca dagua", "original limpo, sem marca de gerador"),
 ("independencia_filtro", "Independencia", "quem filtra nao produziu nem vai subir"),
],
"selo_master": [
 ("assinatura_unica", "Assinatura unica", "uma so assinatura por md5"),
 ("uploader_nao_assina", "Uploader nao assina", "quem sobe nao assina o proprio upload"),
 ("produtor_nao_assina", "Produtor nao assina", "quem produziu nao libera o proprio video"),
 ("selos_mesmo_md5", "Selos no mesmo md5", "todos os selos sobre o md5 exato do candidato"),
 ("quantitativo_completo", "Quantitativo completo", "10/10 + 11o em cada portao exigido"),
 ("sem_condicional", "Sem condicional/parcial", "nenhum selo parcial ou condicional vigente"),
 ("sem_invalidacao", "Sem invalidacao viva", "nenhuma invalidacao/reprovacao vigente sobre o md5"),
 ("evidencias_localizadas", "Evidencias localizadas", "toda evidencia existe e confere"),
 ("registro_completo", "Registro completo", "carimbo_id/dono/timestamp em todos os selos"),
 ("assinante_identificado", "Assinante identificado", "assinante nomeado e responsavel no registro"),
],
"selo_ia": [
 ("rotulo_ativado", "Rotulo de IA ativado", "sinalizacao de conteudo gerado por IA marcada"),
 ("rotulo_confirmado", "Rotulo confirmado apos publicar", "confirmado nos detalhes depois da subida"),
 ("conta_certa_rotulo", "Conta certa", "rotulo marcado na conta/canal de destino"),
 ("video_certo_rotulo", "Video certo", "rotulo no video do md5 candidato, nao em outro"),
 ("sem_ocultar_ia", "Sem ocultar IA", "nenhuma tentativa de esconder geracao por IA"),
 ("declaracao_verdadeira", "Declaracao verdadeira", "declaracao casa com o que foi gerado"),
 ("politica_plataforma", "Politica da plataforma", "conforme a politica vigente da plataforma"),
 ("registro_rotulo", "Registro do rotulo", "prova/print do rotulo registrado"),
 ("conferente_rotulo", "Conferencia independente", "quem confirma nao e o uploader"),
 ("reconfirmacao_ato", "Reconfirmacao no ato", "reconfirmado no ato da subida, nao de memoria"),
],
"anti_duplicado": [
 ("busca_canal", "Busca no canal", "canal conferido: video nao existe la"),
 ("titulo_nao_repetido", "Titulo nao repetido", "nenhum video igual com mesmo titulo"),
 ("md5_nao_postado", "Md5 nao postado", "md5 nunca subiu antes"),
 ("historia_nao_repetida", "Historia nao repetida", "episodio nao e repeticao de outro postado"),
 ("versao_certa", "Versao certa", "versao final, nao rascunho/versao invalidada"),
 ("sem_reupload", "Sem reupload", "nao e reupload de video apagado defeituoso igual"),
 ("crosspost_casa", "Cross-post casa", "se cross-post, plataforma casa e variacao registrada"),
 ("registro_postagens", "Registro de postagens", "fila/registro conferidos antes de subir"),
 ("idempotencia", "Idempotencia", "chave de idempotencia registrada, sem duplo clique"),
 ("conferencia_ao_vivo", "Conferencia ao vivo", "conferido na plataforma ao vivo, nao so no estado"),
],
"pre_voo_conta": [
 ("conta_destino", "Conta de destino", "conta/canal de destino exatos conferidos"),
 ("sessao_viva", "Sessao viva/cofre", "login pela sessao viva/cofre, sem pedir o ja feito"),
 ("handle_confere", "Handle confere", "@ do canal confere com o registro"),
 ("canal_id_confere", "ID do canal confere", "ID do canal confere, nao so o nome"),
 ("sem_conta_errada", "Sem conta errada", "conta errada = abortar com zero acao"),
 ("permissao_postar", "Permissao de postar", "conta pode postar/monetizar (maior de 18 quando exige)"),
 ("horario_canal", "Horario do canal", "horario pelo pais-alvo do canal"),
 ("kit_destino", "Kit do destino", "titulo/descricao/tags na lingua do canal"),
 ("publico_config", "Configuracao de publico", "criancas/nao-criancas e idioma corretos"),
 ("prova_pre_voo", "Prova do pre-voo", "prova registrada antes de qualquer clique de subida"),
],
"veredito_confirmacao": [
 ("certeza_100", "Certeza 100%", "100% de certeza de video completo, abaixo nao passa"),
 ("assistiu_inteiro", "Assistiu inteiro", "Veredito assistiu do comeco ao fim em movimento"),
 ("mapa_igual_renderizado", "Mapa igual renderizado", "mapa de planos igual ao renderizado"),
 ("narracao_palavra", "Narracao palavra por palavra", "ouvida/transcrita palavra por palavra"),
 ("movimento_integral", "Movimento integral", "movimento integral com carimbo ID"),
 ("selos_completos", "Selos completos", "selos completos no mesmo md5, quantitativo fechado"),
 ("comparacao_inveja", "Comparacao (Inveja)", "igualou/superou o referencial superior registrado"),
 ("governo_fiscalizado", "Governo fiscalizado", "separacao de poderes e fiscalizacao aprovada"),
 ("suficiencia", "Suficiencia", "certo mas incompleto = reprovado"),
 ("assinatura_2_0", "Assinatura Veredito 2.0", "Veredito nao libera sozinho; 2.0 assina acima dele"),
],
# --- Shop: mesmo desenho, cada portao com seus 10 ---
"asmodeus_selo_completo": [
 ("produto_certo", "Produto certo", "produto do video e o da vitrine"), ("preco_vivo", "Preco vivo", "preco conferido ao vivo"),
 ("estoque_vivo", "Estoque vivo", "estoque conferido ao vivo"), ("ancora_certa", "Ancora certa", "ancora/link do produto certo"),
 ("edicao_perfeita", "Edicao perfeita", "edicao sem defeito grande"), ("musica_fundo", "Musica de fundo", "fundo presente e medido"),
 ("narracao_melhoria", "Narracao de melhoria", "narracao vende melhoria, nao so mostra"),
 ("referencias_misturadas", "Referencias misturadas", "equipamento + execucao misturados, nao so um lado"),
 ("selo_ia_shop", "Selo de IA", "rotulo de IA confirmado"), ("kit_shop", "Kit completo", "titulo/descricao/hashtags do Shop"),
],
"veredito_confirma_asmodeus": [
 ("certeza_100", "Certeza 100%", "100% de certeza"), ("assistiu_inteiro", "Assistiu inteiro", "do comeco ao fim"),
 ("produto_confere", "Produto confere", "video x vitrine"), ("preco_confere", "Preco confere", "preco do video x vivo"),
 ("sem_promessa_inventada", "Sem promessa inventada", "nenhum ganho prometido sem prova"),
 ("suficiencia", "Suficiencia", "completo, nao so certo"), ("selos_mesmo_md5", "Selos mesmo md5", "quantitativo fechado"),
 ("independencia", "Independencia", "quem confirma nao produziu"), ("registro", "Registro", "assinatura registrada"),
 ("assinatura_2_0", "Assinatura 2.0", "acima do Veredito"),
],
"prova_uso_real": [
 ("uso_real", "Uso real", "produto usado de verdade em cena"), ("execucao_correta", "Execucao correta", "exercicio/uso correto"),
 ("seguranca", "Seguranca", "sem risco demonstrado"), ("antes_depois", "Antes/depois honesto", "sem truque de camera"),
 ("ambiente_real", "Ambiente real", "cenario real de uso"), ("equipamento_visivel", "Equipamento visivel", "produto aparece inteiro"),
 ("referencia_equipamento", "Referencia do equipamento", "detalhe do equipamento mostrado"),
 ("tempo_uso", "Tempo de uso", "tempo suficiente para provar"), ("sem_encenacao_falsa", "Sem encenacao falsa", "nada fingido"),
 ("prova_registrada", "Prova registrada", "evidencia do uso registrada"),
],
"selo_narracao_ouvido": [
 ("ouvido_inteiro", "Ouvido inteiro", "narracao ouvida inteira"), ("naturalidade", "Naturalidade", "expressao entendida sem pensar"),
 ("diccao", "Diccao", "palavra por palavra"), ("ritmo", "Ritmo", "ppm na regua"), ("entonacao", "Entonacao", "energia de venda adulta"),
 ("voz_brasileira", "Voz brasileira", "voz nativa verificada"), ("loudness", "Volume", "LUFS/TP na regua"),
 ("sem_chiado", "Sem chiado", "audio limpo"), ("fundo", "Fundo", "cama abaixo da voz"), ("sincronia", "Sincronia", "voz x cena"),
],
"ancora_preco_estoque": [
 ("ancora_viva", "Ancora viva", "link/ancora abre o produto"), ("preco_vivo", "Preco vivo", "preco atual conferido"),
 ("estoque_vivo", "Estoque vivo", "estoque atual conferido"), ("variante_certa", "Variante certa", "tamanho/cor certos"),
 ("frete_prazo", "Frete/prazo", "sem promessa falsa de prazo"), ("comissao", "Comissao", "comissao registrada"),
 ("loja_certa", "Loja certa", "loja/vendedor certos"), ("sem_preco_velho", "Sem preco velho", "preco nao e de registro antigo"),
 ("conferencia_ao_vivo", "Ao vivo", "conferido na plataforma"), ("registro", "Registro", "prova com hora registrada"),
],
"publi": [
 ("publi_marcada", "Publi marcada", "#publi presente"), ("selo_ia", "Selo de IA", "rotulo confirmado"),
 ("declaracao_verdadeira", "Declaracao verdadeira", "publicidade declarada"), ("politica", "Politica da plataforma", "conforme vigente"),
 ("sem_ocultar", "Sem ocultar", "nada escondido"), ("descricao_publi", "Descricao", "publi na descricao"),
 ("hashtags", "Hashtags", "maximo 5"), ("conta_certa", "Conta certa", "vitrine certa"),
 ("registro", "Registro", "prova registrada"), ("conferencia", "Conferencia independente", "quem confirma nao subiu"),
],
}

def _norm(x):
    return str(x or "").strip().lower()

def validar_portoes_dez(reg, portoes_exigidos):
    """Devolve (faltas, retornos, resumo). Barrado volta p/ correcao;
    a operacao NAO para (retorno carrega operacao_continua=True)."""
    faltas, retornos, resumo = [], [], {}
    md5 = reg.get("md5")
    produtor, uploader = _norm(reg.get("produtor")), _norm(reg.get("uploader"))
    portoes = reg.get("portoes") or {}
    carimbos_vistos = {}
    for portao in portoes_exigidos:
        fatores = CATALOGO.get(portao)
        if not fatores:
            faltas.append(f"dez-subportoes: portao sem catalogo de 10 fatores: {portao}")
            continue
        dados = portoes.get(portao) or {}
        subselos = dados.get("subselos") or {}
        esperados = [f[0] for f in fatores]
        reprovados = []
        for fid in subselos:
            if fid not in esperados:
                faltas.append(f"dez-subportoes {portao}: subportao desconhecido {fid}")
                reprovados.append(fid)
        donos = {}
        aprovados = 0
        for fid, nome, _criterio in fatores:
            s = subselos.get(fid)
            if not isinstance(s, dict):
                faltas.append(f"dez-subportoes {portao}: falta selo do subportao {fid} ({nome})")
                reprovados.append(fid); continue
            problemas = []
            if _norm(s.get("status")) not in VALIDOS:
                problemas.append(f"status nao vigente ({s.get('status')})")
            if s.get("md5") != md5:
                problemas.append("md5 divergente/ausente")
            if not s.get("evidencia"):
                problemas.append("sem evidencia")
            if not s.get("resultado_medido"):
                problemas.append("sem resultado_medido")
            if not s.get("carimbo_id"):
                problemas.append("sem carimbo_id")
            elif s["carimbo_id"] in carimbos_vistos:
                problemas.append(f"carimbo_id repetido ({carimbos_vistos[s['carimbo_id']]})")
            else:
                carimbos_vistos[s["carimbo_id"]] = f"{portao}/{fid}"
            dono = _norm(s.get("dono"))
            if not dono:
                problemas.append("sem dono")
            elif dono in (produtor, uploader) and dono:
                problemas.append("produtor/uploader conferindo o proprio")
            elif dono in donos:
                problemas.append(f"dono repetido no portao (ja conferiu {donos[dono]}); provar para dez distintos")
            else:
                donos[dono] = fid
            if not s.get("timestamp"):
                problemas.append("sem timestamp")
            if problemas:
                faltas.append(f"dez-subportoes {portao}/{fid} ({nome}): " + "; ".join(problemas))
                reprovados.append(fid)
            else:
                aprovados += 1
        # 11o selo: so libera com 10/10
        s11 = dados.get("selo_11") or {}
        p11 = []
        if aprovados != 10:
            p11.append(f"11o selo sem 10/10 (quantitativo {aprovados}/10)")
        if _norm(s11.get("status")) not in VALIDOS:
            p11.append(f"11o selo ausente/nao vigente ({s11.get('status')})")
        if s11.get("md5") != md5:
            p11.append("11o selo md5 divergente/ausente")
        if not s11.get("evidencia"):
            p11.append("11o selo sem evidencia")
        if str(s11.get("quantitativo") or "") != "10/10":
            p11.append("11o selo sem quantitativo 10/10 declarado")
        if not s11.get("carimbo_id"):
            p11.append("11o selo sem carimbo_id")
        elif s11["carimbo_id"] in carimbos_vistos:
            p11.append("11o selo carimbo_id repetido")
        else:
            carimbos_vistos[s11["carimbo_id"]] = f"{portao}/selo_11"
        dono11 = _norm(s11.get("dono"))
        if not dono11:
            p11.append("11o selo sem dono")
        elif dono11 in donos:
            p11.append("11o selo dono ja conferiu subportao do mesmo portao")
        elif dono11 and dono11 in (produtor, uploader):
            p11.append("11o selo assinado por produtor/uploader")
        if not s11.get("timestamp"):
            p11.append("11o selo sem timestamp")
        # TRAVA ANTI-HUMANOIDE (va005/p57): item bloqueante extra, fail-closed.
        # Sem carimbo aprovado com evidencia no mesmo md5, o portao NAO
        # libera nem com 10/10 + 11o. Regua: estetica travada do canal.
        trava_ok = None
        if portao in TRAVA_PORTOES:
            tr = dados.get("trava_anti_humanoide")
            problemas_tr = []
            if not isinstance(tr, dict):
                problemas_tr.append("item bloqueante trava_anti_humanoide ausente")
            else:
                if _norm(tr.get("status")) not in VALIDOS:
                    problemas_tr.append(f"status nao vigente ({tr.get('status')})")
                if tr.get("md5") != md5:
                    problemas_tr.append("md5 divergente/ausente")
                if not tr.get("evidencia"):
                    problemas_tr.append("sem evidencia")
                if not tr.get("resultado_medido"):
                    problemas_tr.append("sem resultado_medido")
                cid_tr = tr.get("carimbo_id")
                if not cid_tr:
                    problemas_tr.append("sem carimbo_id")
                elif cid_tr in carimbos_vistos:
                    problemas_tr.append(f"carimbo_id repetido ({carimbos_vistos[cid_tr]})")
                else:
                    carimbos_vistos[cid_tr] = f"{portao}/trava_anti_humanoide"
                dono_tr = _norm(tr.get("dono"))
                if not dono_tr:
                    problemas_tr.append("sem dono")
                elif dono_tr in (produtor, uploader):
                    problemas_tr.append("produtor/uploader conferindo o proprio")
                if not tr.get("timestamp"):
                    problemas_tr.append("sem timestamp")
            trava_ok = not problemas_tr
            if problemas_tr:
                faltas.append(f"TRAVA ANTI-HUMANOIDE {portao}: " + "; ".join(problemas_tr)
                              + " (humanoide presente ou estetica fora da estetica travada do canal = REPROVA; sem este item aprovado o portao nao libera)")
                reprovados.append("trava_anti_humanoide")
        liberado_portao = aprovados == 10 and not p11 and trava_ok is not False
        if p11:
            faltas.append(f"dez-subportoes {portao}: " + "; ".join(p11))
        resumo[portao] = {"subselos_aprovados": aprovados, "de": 10,
                          "selo_11": "liberado" if liberado_portao else "bloqueado",
                          "trava_anti_humanoide": ("n/a" if trava_ok is None else
                                                   "aprovada" if trava_ok else "bloqueada"),
                          "quantitativo": f"{aprovados}/10" + ("+11" if liberado_portao else "")}
        if not liberado_portao:
            retornos.append({
                "portao": portao, "destino": "correcao",
                "subportoes_reprovados_ou_faltantes": sorted(set(reprovados)),
                "quantitativo": f"{aprovados}/10",
                "operacao_continua": True,
                "instrucao": "item volta para correcao e reentra no portao inteiro; "
                             "a fila/operacao NAO para por causa deste portao, segue o proximo item",
            })
    return faltas, retornos, resumo

def esqueleto(md5, portoes_exigidos):
    """Modelo pendente (tudo reprovado ate provar): fail-closed por construcao."""
    saida = {}
    for p in portoes_exigidos:
        if p not in CATALOGO:
            continue
        entrada = {"subselos": {fid: {"status": "pendente", "md5": md5,
                                       "criterio": criterio}
                                 for fid, _n, criterio in CATALOGO[p]},
                   "selo_11": {"status": "pendente", "md5": md5, "quantitativo": "0/10"}}
        if p in TRAVA_PORTOES:
            entrada["trava_anti_humanoide"] = {"status": "pendente", "md5": md5,
                                               "criterio": TRAVA_CRITERIO}
        saida[p] = entrada
    return saida

if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--esqueleto":
        print(json.dumps(esqueleto(sys.argv[2] if len(sys.argv) > 2 else None,
                                   list(CATALOGO)), ensure_ascii=False, indent=2))
        sys.exit(0)
    reg = json.load(open(sys.argv[1], encoding="utf-8"))
    exigidos = list((reg.get("portoes") or {}).keys()) or list(CATALOGO)
    faltas, retornos, resumo = validar_portoes_dez(reg, exigidos)
    print(json.dumps({"liberado": not faltas, "bloqueios": faltas,
                      "retornos_correcao": retornos, "resumo_quantitativo": resumo},
                     ensure_ascii=False, indent=2))
    sys.exit(0 if not faltas else 2)
