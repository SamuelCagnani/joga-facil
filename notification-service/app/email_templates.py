import html
from datetime import date
from urllib.parse import quote

FRONTEND_PADRAO = "https://joga-facil.app.br"
CAMINHO_LOGO = "/brand/jogafacil-email.png"

ASSUNTOS = {
    "MATCH_CREATED": "Sua partida foi criada — JogaFácil",
    "PLAYER_JOINED": "Atualização na partida — JogaFácil",
    "MATCH_FULL": "Partida lotada — JogaFácil",
    "MATCH_CANCELLED": "Partida cancelada — JogaFácil",
    "PLAYER_LEFT": "Atualização na partida — JogaFácil",
}


def _url(frontend_url=None):
    return (frontend_url or FRONTEND_PADRAO).rstrip("/")


def _logo(frontend_url=None):
    return f"{_url(frontend_url)}{CAMINHO_LOGO}"


def _p(conteudo):
    return (
        '<p style="margin:0 0 16px;color:#475569;font-size:15px;'
        f'line-height:1.6;">{conteudo}</p>'
    )


def _botao(texto, url):
    return (
        '<table role="presentation" cellpadding="0" cellspacing="0" '
        'border="0" style="margin:24px 0;"><tr><td '
        'style="border-radius:10px;background:#10b981;">'
        f'<a href="{html.escape(url, quote=True)}" '
        'style="display:inline-block;padding:14px 28px;color:#03110e;'
        'font-size:15px;font-weight:700;text-decoration:none;'
        f'border-radius:10px;">{html.escape(texto)}</a>'
        "</td></tr></table>"
    )


def _base(preheader, titulo, eyebrow, conteudo, nota, frontend_url=None):
    return f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="color-scheme" content="light">
<title>{html.escape(titulo)}</title>
</head>
<body style="margin:0;padding:0;background:#f1f5f9;font-family:Arial,Helvetica,sans-serif;color:#0f172a;">
<div style="display:none;max-height:0;overflow:hidden;opacity:0;">{html.escape(preheader)}</div>
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="background:#f1f5f9;">
<tr><td align="center" style="padding:32px 12px;">
<table role="presentation" width="600" cellpadding="0" cellspacing="0" border="0" style="width:100%;max-width:600px;background:#ffffff;border-radius:16px;overflow:hidden;">
<tr><td style="background:#03110e;padding:24px 32px;">
<img src="{_logo(frontend_url)}" width="180" height="45" alt="JogaFácil" style="display:block;border:0;outline:none;text-decoration:none;">
</td></tr>
<tr><td style="height:4px;background:#10b981;font-size:0;line-height:0;">&nbsp;</td></tr>
<tr><td style="padding:36px 32px 12px;">
<p style="margin:0 0 8px;color:#059669;font-size:12px;font-weight:700;letter-spacing:1.4px;text-transform:uppercase;">{html.escape(eyebrow)}</p>
<h1 style="margin:0 0 20px;color:#0f172a;font-size:26px;line-height:1.3;font-weight:700;">{html.escape(titulo)}</h1>
{conteudo}
</td></tr>
<tr><td style="padding:8px 32px 32px;">{nota}</td></tr>
<tr><td style="background:#f8fafc;padding:20px 32px;text-align:center;">
<p style="margin:0 0 6px;color:#64748b;font-size:12px;line-height:1.5;">JogaFácil — encontre quadras, monte seu time e jogue mais.</p>
<p style="margin:0;color:#94a3b8;font-size:11px;line-height:1.5;">Este é um e-mail automático; não responda.</p>
</td></tr>
</table>
</td></tr>
</table>
</body>
</html>"""


def _saudacao(nome):
    return f"Olá, {html.escape(nome)}!" if nome else "Olá!"


def _data(dados):
    try:
        return date.fromisoformat(str(dados.get("date"))).strftime("%d/%m/%Y")
    except (TypeError, ValueError):
        return str(dados.get("date") or "")


def _horario(dados):
    inicio = dados.get("start_time") or ""
    fim = dados.get("end_time") or ""
    return f"{inicio} – {fim}" if inicio and fim else inicio or fim


def _link_partida(dados, frontend_url):
    match_id = dados.get("id") or dados.get("match_id")
    if not match_id:
        return f"{_url(frontend_url)}/partidas"
    return f"{_url(frontend_url)}/partidas/{quote(str(match_id))}"


def _texto_evento(tipo, eh_jogador):
    if tipo == "MATCH_CREATED":
        return (
            "Sua partida foi criada",
            "Tudo pronto! Sua partida está publicada e já pode "
            "receber jogadores.",
        )
    if tipo == "PLAYER_JOINED":
        if eh_jogador:
            return (
                "Sua vaga está confirmada",
                "Você entrou na partida. Nos vemos em quadra!",
            )
        return (
            "Um jogador entrou na sua partida",
            "Sua partida tem uma nova confirmação.",
        )
    if tipo == "MATCH_FULL":
        if eh_jogador:
            return (
                "A partida está lotada",
                "Todas as vagas foram preenchidas. Prepare o time!",
            )
        return (
            "Sua partida está lotada",
            "Todas as vagas foram preenchidas. Sua partida está completa.",
        )
    if tipo == "MATCH_CANCELLED":
        if eh_jogador:
            return (
                "A partida foi cancelada",
                "O horário reservado foi liberado.",
            )
        return (
            "Sua partida foi cancelada",
            "O horário reservado foi liberado.",
        )
    if tipo == "PLAYER_LEFT":
        if eh_jogador:
            return (
                "Você saiu da partida",
                "Sua vaga foi liberada para outro jogador.",
            )
        return (
            "Um jogador saiu da partida",
            "Uma vaga foi liberada na sua partida.",
        )
    return (
        "Atualização na partida",
        "A partida teve uma atualização.",
    )


def _card(dados):
    titulo = html.escape(str(dados.get("title") or "Partida"))
    quadra = html.escape(str(dados.get("court_name") or ""))
    local = html.escape(str(dados.get("establishment_name") or ""))
    detalhe_local = " · ".join(
        parte for parte in (quadra, local) if parte
    )
    return (
        '<table role="presentation" width="100%" cellpadding="0" '
        'cellspacing="0" border="0" style="margin:0 0 8px;">'
        '<tr><td style="padding:16px 18px;background:#f8fafc;'
        "border:1px solid #e2e8f0;border-left:4px solid #10b981;"
        'border-radius:10px;">'
        '<p style="margin:0 0 6px;color:#0f172a;font-size:17px;'
        f'font-weight:700;">{titulo}</p>'
        '<p style="margin:0 0 4px;color:#475569;font-size:14px;">'
        f"{detalhe_local}</p>"
        '<p style="margin:0;color:#475569;font-size:14px;">'
        f"{html.escape(_data(dados))} · {html.escape(_horario(dados))}</p>"
        "</td></tr></table>"
    )


def email_partida(evento, destinatario, nome=None, frontend_url=None):
    tipo = evento.get("type", "")
    dados = evento.get("data") or {}
    eh_jogador = (
        destinatario == dados.get("player_email")
        and destinatario != dados.get("organizer_email")
    )
    titulo, intro = _texto_evento(tipo, eh_jogador)
    saudacao = _saudacao(nome)
    link = _link_partida(dados, frontend_url)
    assunto = ASSUNTOS.get(tipo, "Atualização na partida — JogaFácil")

    texto = (
        f"{saudacao}\n\n{titulo}\n{intro}\n\n"
        f"Partida: {dados.get('title', '')}\n"
        f"Quadra: {dados.get('court_name', '')}\n"
        f"Data: {_data(dados)} · {_horario(dados)}\n\n"
        f"Ver partida: {link}\n"
    )
    conteudo = (
        _p(f"<strong>{saudacao}</strong>")
        + _p(html.escape(intro))
        + _card(dados)
        + _botao("Ver partida", link)
    )
    nota = _p(
        "Você recebeu este e-mail porque organiza ou participa "
        "desta partida."
    )
    html_email = _base(
        f"{titulo} — JogaFácil",
        titulo,
        "Atualização da partida",
        conteudo,
        nota,
        frontend_url,
    )
    return assunto, texto, html_email
