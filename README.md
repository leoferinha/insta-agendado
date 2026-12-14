# Instagram agendado (GitHub Actions)

Publica posts, carrosséis, stories e reels no Instagram no horário marcado, rodando de graça nos servidores do GitHub. O PC não precisa ficar ligado.

## Como agendar um post

Crie uma pasta dentro de `posts/` com o nome:

```
AAAA-MM-DD_HH-MM_tipo_descricao-opcional
```

| Exemplo de pasta | O que sai |
|---|---|
| `2026-12-20_09-00_post_natal` com `1.jpg` + `legenda.txt` | foto no feed |
| `2026-12-20_12-00_post_dicas` com `1.jpg`, `2.jpg`, `3.jpg` | carrossel (até 10, na ordem do nome) |
| `2026-12-20_18-30_story` com `1.jpg`, `2.mp4` | 2 stories, em sequência |
| `2026-12-21_19-00_reels_oracao` com `video.mp4` + `legenda.txt` | reels |

- O horário é o **de Brasília**. O robô confere a cada 15 minutos, então o post sai entre o horário marcado e uns 15–20 minutos depois.
- A **legenda** vai em `legenda.txt` (pode ter quebras de linha, emojis e hashtags). Story não tem legenda.
- As **imagens** precisam ser **.jpg** (PNG não é aceito). No feed a proporção vai de 4:5 até 1,91:1; nos stories o ideal é 1080×1920.
- Os **vídeos** devem ser .mp4 ou .mov.
- O que já saiu fica anotado em `publicados.json`. Para **republicar** ou **tentar de novo** depois de um erro, apague a entrada da pasta nesse arquivo.

Dá para fazer tudo pelo site do GitHub, inclusive pelo celular: entre na pasta `posts`, clique em **Add file → Upload files** e arraste a pasta. Ou, pelo PC, use o GitHub Desktop.

> ⚠️ O repositório é **público** (é isso que deixa as imagens com link público de graça). Quem achar o repositório vê os posts antes de saírem.

---

## Configuração (uma vez só)

### 1. Instagram: conta profissional
No app do Instagram: **Configurações → Tipo de conta e ferramentas → Mudar para conta profissional** (Criador ou Empresa).

### 2. Meta: criar o app e gerar o token
1. Entre em <https://developers.facebook.com>, depois **Meus apps → Criar app**.
2. Escolha o caso de uso do **Instagram** (algo como "Gerenciar mensagens e conteúdo no Instagram"). O app pode ficar em modo de desenvolvimento, porque você só vai usar na sua própria conta.
3. No app, vá em **Instagram → Configuração da API com login do Instagram**.
4. Em **Gerar tokens de acesso**, clique em **Adicionar conta** e entre com a sua conta do Instagram. Se pedir, aceite o convite de testador em **Instagram → Configurações → Apps e sites → Convites de testador**.
5. Clique em **Gerar token** e copie o token. Ele vale 60 dias, e o robô renova sozinho toda semana.

As permissões necessárias são `instagram_business_basic` e `instagram_business_content_publish`. Os nomes dos menus da Meta mudam de vez em quando, mas o caminho é esse.

### 3. GitHub: criar o repositório
1. Em <https://github.com/new>, crie um repositório **Public** (ex.: `insta-agendado`).
2. Clique em **uploading an existing file** e arraste **todo o conteúdo** desta pasta, inclusive a pasta `.github` e o arquivo `.nojekyll`. Depois clique em **Commit changes**.

### 4. GitHub Pages (é o que deixa as imagens com link público)
No repositório: **Settings → Pages → Build and deployment → Source: Deploy from a branch**, depois **Branch: main / (root) → Save**.
Em 1–2 minutos, as imagens ficam em `https://SEU-USUARIO.github.io/insta-agendado/posts/...`.

### 5. Guardar o token
**Settings → Secrets and variables → Actions → New repository secret**
- Name: `IG_TOKEN`
- Secret: o token da Meta

### 6. Token do GitHub (para a renovação automática)
1. Em <https://github.com/settings/personal-access-tokens/new> (Fine-grained token):
   - Expiration: o maior prazo que aparecer
   - Repository access: **Only select repositories** → `insta-agendado`
   - Permissions → Repository permissions → **Secrets: Read and write**
2. Copie o token e crie outro secret no repositório: Name `GH_PAT`, com esse valor.

### 7. Testar
1. Aba **Actions**. Se o GitHub pedir, clique em **I understand my workflows, go ahead and enable them**.
2. Abra **Publicar no Instagram → Run workflow** e deixe marcado "Só testar".
3. Abra a execução. Deve aparecer `Conta conectada: @suaconta` e a pasta de exemplo com "ok, mídias no ar".
4. Rode também **Renovar token do Instagram → Run workflow** para conferir que a renovação funciona.

Pronto. Depois disso, é só ir colocando pastas em `posts/`. Pode apagar a pasta `2099-01-01_09-00_story_exemplo`.

---

## Se der problema
- **A execução ficou vermelha:** o GitHub te manda e-mail. Abra a execução para ver a mensagem; ela também fica anotada em `publicados.json`.
- **"mídia ainda não está no ar":** o GitHub Pages ainda não publicou o arquivo. Ele tenta de novo sozinho na próxima rodada.
- **Token vencido** (ex.: a renovação falhou por semanas): gere outro no painel da Meta (passo 2) e atualize o secret `IG_TOKEN`.
- **"Scheduled workflows disabled":** o GitHub desliga agendamentos de repositórios sem atividade há 60 dias. É só entrar em Actions e reativar.
- **Limite do Instagram:** 100 publicações por dia via API. O robô publica no máximo 5 por rodada.
