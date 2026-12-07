import html
from urllib.parse import quote

FRONTEND_PADRAO = "https://joga-facil.app.br"
CAMINHO_LOGO = "/brand/jogafacil-email.png"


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


def _codigo_box(codigo):
    return (
        '<div style="margin:24px 0;padding:20px;background:#ecfdf5;'
        'border:1px solid #a7f3d0;border-radius:12px;text-align:center;">'
        '<div style="font-family:\'Courier New\',Consolas,monospace;'
        "font-size:34px;line-height:1.2;font-weight:700;"
        'letter-spacing:10px;color:#065f46;">'
        f"{html.escape(codigo)}</div></div>"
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


def email_verificacao(nome, email, codigo, frontend_url=None):
    base = _url(frontend_url)
    link = f"{base}/verificar-email?email={quote(email)}"
    saudacao = _saudacao(nome)
    assunto = "Confirme seu e-mail no JogaFácil"
    texto = (
        f"{saudacao}\n\n"
        "Recebemos seu cadastro no JogaFácil.\n"
        f"Seu código de verificação é {codigo}.\n"
        "Ele expira em 15 minutos.\n\n"
        f"Confirme em: {link}\n"
    )
    conteudo = (
        _p(f"<strong>{saudacao}</strong>")
        + _p(
            "Recebemos seu cadastro no JogaFácil. Use o código abaixo "
            "para confirmar seu e-mail."
        )
        + _codigo_box(codigo)
        + _p("O código expira em <strong>15 minutos</strong>.")
        + _botao("Verificar e-mail", link)
    )
    nota = _p("Se você não criou esta conta, ignore este e-mail.")
    html_email = _base(
        "Confirme seu e-mail para começar a usar o JogaFácil.",
        "Confirme seu e-mail",
        "Verificação de e-mail",
        conteudo,
        nota,
        frontend_url,
    )
    return assunto, texto, html_email


def email_reset(nome, email, codigo, frontend_url=None):
    base = _url(frontend_url)
    link = f"{base}/redefinir-senha?email={quote(email)}"
    saudacao = _saudacao(nome)
    assunto = "Redefinição de senha — JogaFácil"
    texto = (
        f"{saudacao}\n\n"
        "Recebemos um pedido de recuperação de senha.\n"
        f"Seu código de recuperação é {codigo}.\n"
        "Ele expira em 15 minutos.\n\n"
        f"Redefina em: {link}\n"
    )
    conteudo = (
        _p(f"<strong>{saudacao}</strong>")
        + _p(
            "Recebemos um pedido para redefinir a senha da sua conta. "
            "Use o código abaixo para continuar."
        )
        + _codigo_box(codigo)
        + _p("O código expira em <strong>15 minutos</strong>.")
        + _botao("Redefinir senha", link)
    )
    nota = _p(
        "Se não foi você, ignore este e-mail; sua senha continua a mesma."
    )
    html_email = _base(
        "Código de recuperação de senha do JogaFácil.",
        "Redefina sua senha",
        "Recuperação de senha",
        conteudo,
        nota,
        frontend_url,
    )
    return assunto, texto, html_email
