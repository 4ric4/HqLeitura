# QuadroFlix Comic Shop

Loja retrô de HQs feita em Vue 3 + Vite. A página inicial mostra somente as prateleiras Marvel, DC e outras editoras. Os dados de cada prateleira são carregados quando ela é aberta; as capas usam carregamento tardio e a biblioteca e as coleções mostram dez itens por vez, com opção “Ver mais”. A busca localiza sagas, edições e HQs individuais.

## Rodar

```bash
npm install
npm run dev
```

O projeto fixa Vite 5, compatível com Node 18. Para gerar produção: `npm run build`.

## Renovar o catálogo quando solicitado

Execute `./atualizar-catalogo.sh` para reler `../catalogo.jsonl`, remover duplicatas por título e recriar os arquivos compactos por editora em `public/data/`. A interface só carrega a editora escolhida.

## Leitura no site

Clique em **Baixar HQ** para abrir o link da edição. Depois de baixar o arquivo, use **Ler arquivo** e selecione o arquivo salvo: o leitor integrado abre PDF e CBZ. CBR usa RAR e precisa de um leitor de quadrinhos instalado no aparelho; o navegador informa isso ao selecionar esse formato.

## Minha biblioteca e progresso

`Baixar HQ` abre o link do catálogo e guarda a edição na biblioteca local. Na primeira leitura, associe o arquivo baixado à HQ. Em navegadores com File System Access API, o site lembra essa associação local; depois, **Ler / continuar** reabre o arquivo sem pedir para selecioná-lo outra vez e restaura a página CBZ. PDF abre no visualizador do navegador, que não informa a página atual ao site.

## Login e sincronização Firebase

1. Copie `.env.example` para `.env.local` e preencha os dados da aplicação Web Firebase.
2. No Firebase Console, habilite Authentication por e-mail/senha e crie o banco Cloud Firestore.
3. Publique as regras em `firestore.rules`.
4. Rode `npm install` e reinicie `npm run dev`.

Sem essas credenciais, a biblioteca segue funcionando no armazenamento local do navegador, mas login e sincronização ficam desativados.

## Leitura online pelo Cloudflare R2

Para cada edição enviada ao R2, adicione a URL pública do objeto no registro correspondente do JSON da editora, usando o campo `r2_url`:

```json
{
  "nome": "Nome da HQ",
  "saga": "Nome da saga",
  "r2_url": "https://hq.seudominio.com/marvel/nome-da-hq.cbz"
}
```

O botão da edição mostra **Ler online** e abre CBZ ou PDF no leitor do site. PDFs usam uma página em canvas por vez, com navegação por botões, teclado e gesto no celular, zoom com controles, duplo clique ou pinça, tela cheia e arrasto quando ampliados. A página atual fica salva na biblioteca local; com login Firebase configurado, sincroniza o progresso na conta. O leitor salva a página atual na biblioteca local; com login Firebase configurado, sincroniza o progresso na conta. Para carregar o PDF sob demanda por faixas de bytes, o CORS do R2 precisa permitir a origem do site e `GET`/`HEAD`. Uma regra típica é:

```json
[{"AllowedOrigins":["http://localhost:5173","http://127.0.0.1:5173"],"AllowedMethods":["GET","HEAD"],"AllowedHeaders":["Range"],"ExposeHeaders":["Accept-Ranges","Content-Range","Content-Length"],"MaxAgeSeconds":3600}]
```

Adicione também o domínio publicado do site em `AllowedOrigins` quando fizer o deploy. As miniaturas aceitam o campo opcional `cover_url`; a imagem é carregada remotamente e com lazy loading, sem entrar nos arquivos do projeto. O bucket precisa permitir leitura pública dos objetos (ou usar URLs assinadas ainda válidas). Não coloque chave de API, token nem credenciais S3 no Vue; elas dariam acesso a quem abrir o site. Para CBR, disponibilize uma cópia CBZ, pois o navegador não descompacta RAR.
# HqLeitura
# HqLeitura
