<p align="center"><img src="furarte_karaoke/recursos/logo.png" width="360" alt="FurArte"></p>

# FurArte Karaokê — App by yoshirovr

**[Português](#português) · [English](#english)**

---

## Português

App de karaokê pra usar **ao vivo, com duas telas**: na sua tela fica o painel do operador e na segunda tela (TV/projetor) passa o vídeo do karaokê.

### O que ele faz
- **Busca** de karaokês do YouTube (com miniaturas) e aba com o **YouTube de verdade** pra navegar — escolheu o vídeo, clica em **Adicionar à fila** e digita o nome de quem vai cantar (Enter já confirma).
- **Fila** em ordem de chegada; dá pra **arrastar** pra reordenar. Avisa se a pessoa já tem música na fila.
- Os vídeos são **baixados** em segundo plano (sem anúncio na hora de cantar) e ficam numa **biblioteca** — da próxima vez aparecem primeiro e tocam sem internet. Se a vez chegar antes de terminar de baixar, toca direto da internet.
- **Tom** (♭/♯, de −6 a +6 semitons) por música, e dá pra mudar **ao vivo**, no meio da música.
- **Volume igualado** sozinho entre os vídeos, mais um ajuste de volume por música.
- Na segunda tela:
  - quando a fila está vazia, aparece um **céu animado da FurArte** com "Peça sua música!";
  - quando acaba uma música, aparece o **cartaz do próximo(a)**, com o nome e a música e um "ta-dá";
  - opcional: **Começar sozinho** depois de 5 a 60 s, com a contagem no cartaz e no botão (pra não precisar clicar);
  - durante a música, aparecem uma faixa **"Cantando agora"** no começo, **"Próximo:"** no final e a pata no canto.
- **Cadastro de pessoas**: quem canta fica salvo entre as noites. Na hora de adicionar, é só escolher o nome no menu (ou digitar um novo, que já entra no cadastro). Na aba **Pessoas** dá pra procurar, renomear, juntar nomes repetidos e apagar.
- **Tirar a voz**, escolhido na hora de adicionar:
  - **rápido (sem IA)**: um filtro tira na hora o que está no centro do som, onde quase sempre fica a voz. Não precisa esperar nada; em algumas músicas a voz só fica mais baixa. O botão **Voz guia** (V) desliga o filtro ao vivo.
  - **IA**: o app faz a versão sem voz depois de baixar (modelo MDX-Net do Ultimate Vocal Remover, roda no próprio PC; na primeira vez baixa o modelo, ~64 MB). A original continua guardada e o botão **Voz guia** (V) liga a voz de volta ao vivo. Enquanto a IA trabalha, a pessoa continua no topo da fila e a vez passa pro próximo que está pronto.
    No Windows dá pra ligar a IA na placa de vídeo em **Configurações** (qualquer placa com DirectX 12): uma música de 5 min fica pronta em menos de 1 min, em vez de uns 3 no processador.
- Aba **Biblioteca** com todas as músicas já baixadas e barra de pesquisa (ordem: mais cantadas, mais recentes ou A–Z).
- **Mini-prévia** da segunda tela no painel, botão de **PÂNICO** (F12) e **histórico da noite** com exportação (.txt / .csv). Dois cliques numa música do histórico colocam ela na fila de novo, e dá pra mudar antes quem canta, o nome e o tom.
- **Próximos na TV**: o vídeo encolhe um pouco e a lista dos próximos a cantar entra pela direita, com animação. Sozinha ela aparece só no começo de cada música (tempo nas Configurações); o botão **📋 Próximos na TV** (ou a tecla P) deixa ela fixa o tempo todo.
- **Trava do tom**: a música que está tocando começa com o tom travado (🔒 **Liberar tom** no painel Agora), pra ninguém mudar sem querer. Trava de novo sozinha a cada música.
- **Sincronia da letra**: se a letra aparece fora do tempo do canto, os botões **Letra atrasada / Letra adiantada** corrigem 0,05 s por clique, e fica salvo naquela música. Se for em todas (TV ou som com atraso), ajuste a sincronia do equipamento nas Configurações.
- **Fila**: arraste ou use ▲▼ pra mudar a ordem; clique no tom pra mudar. Títulos longos quebram em até 2 linhas.
- **Atalhos**: Espaço = começar/pausar · ↑↓ = tom · N = pular · V = voz guia · P = próximos na TV · F12 = pânico.
- **Se atualiza sozinho**: quando sai versão nova aparece um aviso com "Atualizar agora".

### Baixar
Pegue a versão mais nova em **[Releases](https://github.com/yoshirovr/furarte-karaoke/releases/latest)**:
- **Windows 10/11**: `FurArteKaraoke.exe`. É só abrir. Na primeira vez ele baixa o player (mpv), o ffmpeg, o yt-dlp e o deno (~200 MB).
- **Linux**: `FurArteKaraoke-x86_64.AppImage`. Rode `chmod +x FurArteKaraoke-x86_64.AppImage` e abra. Precisa de uma distro de 2024 pra frente (Ubuntu 24.04, Fedora 40…). No Wayland ele roda via XWayland. O navegador da aba YouTube abre sem placa de vídeo (mais estável; dá pra mudar em Configurações). Se ele fechar sozinho, mande os arquivos `furarte.log` e `furarte-crash.log` de `~/.local/share/FurArteKaraoke/` junto com o problema.

> O Windows pode mostrar "O Windows protegeu o computador" porque o .exe não é assinado: clique em **Mais informações → Executar assim mesmo**.

### Como usar numa noite de karaokê
1. Ligue a TV/projetor como **segunda tela** (modo "Estender"). O app abre o karaokê nela sozinho. Em ⚙ Configurações dá pra escolher a tela e a saída de som.
2. Busque a música, clique em **Adicionar à fila** e digite o nome.
3. **Chamar próximo** mostra o cartaz na TV. Quando a pessoa estiver com o microfone, clique em **Começar**.
4. Quando a música acaba, o cartaz do próximo aparece sozinho, e o app espera você clicar em **Começar** de novo.

### Rodar pelo código
```
pip install -r requirements.txt
python rodar.py
```
No Linux, instale antes a libmpv: `sudo apt install libmpv2`.

### Gerar os executáveis
- Windows: `tools\empacotar\compilar_exe.bat`
- Linux: `bash tools/empacotar/compilar_appimage.sh`
- Publicar uma tag `vX.Y.Z` faz o GitHub Actions gerar os dois e criar a release (que o app usa pra se atualizar).

---

## English

A karaoke app for **live events with two screens**: the operator panel stays on your monitor and the karaoke video plays on the second screen (TV or projector).

### Features
- **Search** YouTube karaoke videos (with thumbnails), plus a tab with the **real YouTube** to browse. Pick a video, click **Add to queue** and type the singer's name (Enter confirms).
- **Queue** in arrival order, with **drag** to reorder. It warns you when someone already has a song in the queue.
- Videos are **downloaded** in the background, so there are no ads while people sing. They stay in a **library**, show up first next time and play offline. If someone's turn comes before the download finishes, the video streams instead.
- **Key change** per song (♭/♯, −6 to +6 semitones), which also works **live**, mid-song.
- **Automatic volume matching** between videos, plus a per-song volume.
- On the second screen:
  - an **animated FurArte sky** with "Request your song!" while the queue is empty;
  - a big **"Up next" poster** with the name and song, plus a "ta-da", when a song ends;
  - optional: **Start by itself** after 5 to 60 s, with a countdown on the poster and the button (no clicking needed);
  - a **"Now singing"** banner at the start of each song, **"Next:"** near the end and the paw watermark in the corner.
- **People list**: singers are remembered across nights. When adding a song, pick the name from the drop-down (or type a new one and it gets added). The **People** tab lets you search, rename, merge duplicates and delete.
- **Vocal removal**, chosen when adding a song:
  - **quick (no AI)**: a filter instantly removes whatever is in the center of the mix, where the vocals almost always are. No waiting; on some songs the vocals just get quieter. The **Guide vocals** button (V) turns the filter off live.
  - **AI**: the app makes a no-vocals version after downloading it (Ultimate Vocal Remover's MDX-Net model, running on your own PC; the model, ~64 MB, downloads the first time). The original is kept, and the **Guide vocals** button (V) brings the voice back live. While the AI works, that singer stays at the top of the queue and the next ready singer goes first.
    On Windows you can run the AI on the graphics card in **Settings** (any DirectX 12 card): a 5-min song is ready in under 1 min instead of about 3 on the processor.
- A **Library** tab with every downloaded song and a search bar (sort by most sung, newest or A–Z).
- **Mini preview** of the second screen, a **PANIC** button (F12) and **tonight's history** with export. Double-click a song in the history to queue it again, after adjusting the singer, title and key.
- **Up next on TV**: the video shrinks a little and the list of the next singers slides in from the right. On its own it only shows at the start of each song (time in Settings); the **📋 Up next on TV** button (or the P key) keeps it there all the time.
- **Key lock**: the song that is playing starts with its key locked (🔒 **Unlock key** in the Now panel), so nobody changes it by accident. It locks again on every song.
- **Lyrics sync**: if the lyrics are off from the singing, the **Lyrics late / Lyrics early** buttons fix it 0.05 s per click, saved for that song. If it happens on every song (TV or sound system lag), set the equipment sync in Settings.
- **Queue**: drag or use ▲▼ to reorder; click the key to change it. Long titles wrap to up to 2 lines.
- **Shortcuts**: Space = start/pause · ↑↓ = key · N = skip · V = guide vocals · P = up next on TV · F12 = panic.
- **Self-updating**: when a new version is out, a notice with "Update now" shows up.

### Download
Get the latest version from **[Releases](https://github.com/yoshirovr/furarte-karaoke/releases/latest)**:
- **Windows 10/11**: `FurArteKaraoke.exe`. On first run it downloads mpv, ffmpeg, yt-dlp and deno (~200 MB).
- **Linux**: `FurArteKaraoke-x86_64.AppImage`. Make it executable with `chmod +x` and run it. It needs a 2024+ distro (Ubuntu 24.04, Fedora 40…) and runs under XWayland on Wayland. The YouTube tab's browser runs without the graphics card (more stable; you can change it in Settings). If it closes by itself, send `furarte.log` and `furarte-crash.log` from `~/.local/share/FurArteKaraoke/` with the report.

### Run from source
```
pip install -r requirements.txt
python rodar.py
```

---

GPL-3.0 · Made by [yoshirovr](https://yoshirovr.com) for FurArte. Uses [mpv](https://mpv.io), [yt-dlp](https://github.com/yt-dlp/yt-dlp), [FFmpeg](https://ffmpeg.org), [Qt for Python](https://www.qt.io/qt-for-python), [ONNX Runtime](https://onnxruntime.ai), the UVR-MDX-NET-Inst_HQ_3 model from [Ultimate Vocal Remover](https://github.com/Anjok07/ultimatevocalremovergui) and the [Russo One](https://fonts.google.com/specimen/Russo+One) font (OFL).
