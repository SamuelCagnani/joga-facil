# OAuth Google — login e cadastro

Status: ativo em 06/12/2026.

O JogaFácil usa Google OAuth 2.0 com **Authorization Code + PKCE**. O backend
troca o código, valida o ID token e emite o JWT local com papel e
`token_version`, mantendo o modelo de autorização existente.

## URLs

| Item | Valor |
|---|---|
| Redirect URI produção | `https://joga-facil.app.br/api/auth/google/callback` |
| Redirect URI local | `http://localhost:8001/auth/google/callback` |
| Callback do frontend | `https://joga-facil.app.br/oauth/callback` |
| Config | `GET /api/auth/oauth/config` |

## Fluxo

```
Login/Cadastro
  -> GET /api/auth/google/start?role=PLAYER|OWNER
       gera state, nonce e PKCE; salva state no DynamoDB; seta cookie HttpOnly
  -> Google (consentimento)
  -> GET /api/auth/google/callback?code=...&state=...
       valida state/cookie, troca code, valida ID token,
       cria/vincula usuário e gera código de login de uso único
  -> 302 /oauth/callback?code=...
  -> POST /api/auth/oauth/exchange { code }
       consome o código e devolve { token, user }
```

## Backend

Arquivos principais:

- `user-service/app/oauth.py` — state, PKCE, nonce, troca do código, validação
  do ID token, criação/vínculo e código de uso único.
- `user-service/app/main.py` — rotas e emissão do JWT local.
- `user-service/app/database.py` — usuário OAuth e vínculo
  `OAUTH#google#<sub>`.

Itens no DynamoDB:

| Item | PK | SK | Conteúdo |
|---|---|---|---|
| Vínculo Google | `OAUTH#google#<sub>` | `PROFILE` | `user_id`, `email` |
| State | `OAUTH_STATE#<state>` | `STATE` | `role`, `code_verifier`, `nonce`, TTL |
| Código de login | `OAUTH_CODE#<code>` | `CODE` | `user_id`, TTL (2 min) |

Regras:

- novo usuário pelo login/cadastro de jogador → `PLAYER`;
- novo usuário pelo `/cadastro-dono` → `OWNER`;
- usuário Google existente mantém o papel atual;
- e-mail já cadastrado com senha local → erro `email_exists`, **sem vínculo
  automático**;
- conta Google existente tentando criar como dono → `role_mismatch`;
- sem `password_hash`; o usuário pode definir uma senha depois em `/perfil`.

Segurança:

- `state` + cookie HttpOnly/Secure/SameSite=Lax;
- PKCE S256 e `nonce` validado no ID token;
- validação de assinatura, `iss`, `aud`, `exp` e `email_verified`;
- código de login de uso único, curto e consumido atomicamente;
- sem auto-vínculo com contas locais;
- client secret no Secrets Manager, nunca no repositório.

## Google Cloud

- OAuth Client: **Web application**;
- Authorized redirect URIs: produção e, opcionalmente, local;
- Consent screen: External, em **Testing**, com os usuários de teste (seu Gmail
  e o do professor);
- Escopos: `openid`, `email`, `profile`;
- Domínio autorizado: `joga-facil.app.br` (se o Google pedir, verifique no
  Search Console).

## GitHub e Terraform

- Environment: `Google OAuth`;
- Variable: `GOOGLE_CLIENT_ID`;
- Secret: `GOOGLE_CLIENT_SECRET`;
- O workflow de deploy referencia `environment: "Google OAuth"` e passa
  `TF_VAR_google_client_id`/`TF_VAR_google_client_secret`;
- Terraform grava `jogafacil-dev/google_oauth` no Secrets Manager e injeta as
  variáveis no user-service;
- A trust policy da role OIDC aceita a branch `main` e o environment
  `Google OAuth`.

## Testes

- Backend: 50 testes no user-service, incluindo state, callback, troca de
  código, conflito de e-mail local, papel, uso único e validação de nonce.
- E2E: 21 testes no total; 3 específicos de OAuth:
  - botão no login com papel `PLAYER`;
  - botões no cadastro de jogador (`PLAYER`) e de dono (`OWNER`);
  - página de callback com erro amigável.
- O consentimento real do Google é validado manualmente (não é automatizável
  de forma confiável no CI).

## Demonstração manual

1. Abra `https://joga-facil.app.br/login`.
2. Clique em **Entrar com Google** e escolha um usuário de teste.
3. Aceite o consentimento; você volta logado.
4. Para dono: abra `/cadastro-dono`, clique em **Criar conta de dono com
   Google** e use uma conta Google ainda não usada no JogaFácil; o usuário será
   criado como `OWNER` e cairá no `/painel`.
5. Teste o conflito: tente entrar com Google usando o e-mail de uma conta local
   existente; deve aparecer a mensagem para entrar com senha.

## Troubleshooting

| Sintoma | Causa provável |
|---|---|
| `redirect_uri_mismatch` | URI do Google diferente da configurada no backend |
| `Access blocked` / app em teste | conta não está em **Test users** |
| `invalid_state` | cookie não chegou ou expirou; tente novamente |
| `email_exists` | já existe conta local com esse e-mail |
| `role_mismatch` | conta Google existente tem outro papel |
| 404 nas rotas OAuth | rolling update do ECS; aguarde a tarefa nova |
| `google_error` | troca do código com o Google falhou |

## Limitações

- App Google em Testing: só os test users entram.
- Sem refresh token; o JWT local continua com expiração de 1h.
- Verificação de e-mail e recuperação de senha por e-mail ficam no backlog
  (`docs/BACKLOG.md`).
