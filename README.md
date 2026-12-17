<p align="center"><img src="furarte_karaoke/recursos/logo.png" width="360" alt="FurArte"></p>

# FurArte Karaokê — App by yoshirovr

**[Português](#português) · [English](#english)**

---

## Português

App de karaokê pra usar **ao vivo, com duas telas**: na sua tela fica o painel do operador e na segunda tela (TV/projetor) passa o vídeo do karaokê.

### O que ele faz
- **Busca** de karaokês do YouTube (com miniaturas) e aba com o **YouTube de verdade** pra navegar — escolheu o vídeo, clica em **Adicionar à fila** e digita o nome de quem vai cantar (Enter já confirma).
- **Música e artista separados**: o título do vídeo ("Tim Maia - Gostava Tanto de Você (Karaokê)") vira música + artista, sem o que está entre parênteses. Pra saber qual lado é o artista, o app olha o nome do canal e os artistas que já estão na biblioteca; sem pista, usa "Artista - Música" (o KaraFun, que faz ao contrário, já é reconhecido). Na hora de adicionar dá pra corrigir o **Artista** (com sugestões da biblioteca) ou trocar os dois com **⇄**, e a correção fica guardada na biblioteca. O artista aparece na fila e na TV (cartaz do próximo, faixas e painel Próximos).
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
- A aba **YouTube** é descarregada se ninguém voltar nela em 5 minutos (libera memória e para o som que estava lá); ao voltar, ela reabre na mesma página.
- Aba **Biblioteca** com todas as músicas já baixadas e barra de pesquisa (ordem: mais cantadas, mais recentes ou A–Z).
- **Mini-prévia** da segunda tela no painel, botão de **PÂNICO** (F12) e **histórico da noite** com exportação (.txt / .csv). Dois cliques numa música do histórico colocam ela na fila de novo, e dá pra mudar antes quem canta, o nome e o tom.
- **Próximos na TV**: o vídeo encolhe um pouco e a lista dos próximos a cantar entra pela direita, com animação. Sozinha ela aparece só no começo de cada música (tempo nas Configurações); o botão **📋 Próximos na TV** (ou a tecla P) deixa ela fixa o tempo todo. Em cima fica o **relógio** e, em cada pessoa, o **horário previsto** da vez dela (o que falta da música de agora + as músicas antes + uns 45 s de troca, ou o tempo do Começar sozinho).
- **Trava do tom**: a música que está tocando começa com o tom travado (🔒 **Liberar tom** no painel Agora), pra ninguém mudar sem querer. Trava de novo sozinha a cada música.
- **Sincronia da letra**: se a letra aparece fora do tempo do canto, os botões **Letra atrasada / Letra adiantada** corrigem 0,05 s por clique, e fica salvo naquela música. Se for em todas (TV ou som com atraso), ajuste a sincronia do equipamento nas Configurações.
- **Fila**: segure a alça **≡** e arraste, ou use ▲▼, pra mudar a ordem (no resto da linha o toque não arrasta sem querer); clique no tom pra mudar. Títulos longos quebram em até 2 linhas.
- **Modo quiosque** (Configurações): tela cheia, as caixas abrem dentro da janela, nada abre o navegador ou as pastas do sistema e só dá pra fechar pelo botão **⏻ Sair**, que confirma e pede o PIN (opcional). Veja [Modo quiosque no Linux](#modo-quiosque-no-linux).
- **Limpar fila / Nova noite** (Configurações, protegidos pelo PIN no quiosque): **Limpar fila** tira todas as músicas da fila (a que está tocando continua); **Nova noite** limpa a fila e o histórico de uma vez e oferece exportar o histórico antes. Os dois dão pra **desfazer** por 20 s numa faixa na janela principal.
- **Importar músicas do computador** (Configurações → Biblioteca, protegido pelo PIN no quiosque): escolha arquivos ou uma pasta inteira (com subpastas). Vídeo (mp4, mkv, webm, avi, mov) ou só áudio (mp3, m4a, flac, ogg, wav, opus). Antes de importar aparece uma lista pra conferir: nome da música e artista (das tags do arquivo ou do nome "Artista - Música"), dá pra corrigir e desmarcar. Só entram arquivos de mídia de verdade (conferidos pelo ffmpeg; nada é executado), e o que já está na biblioteca vem desmarcado. Os arquivos são **copiados** pra biblioteca e aparecem na busca com 📁. Vídeos que **já são de karaokê** (nome com karaokê, playback ou instrumental) vêm marcados 🎤: não buscam letra nem ganham letra por cima. Se o palpite errar, é só desmarcar.
- **Letra na TV** pras músicas importadas: o app busca a letra na internet (LRCLIB) ao importar. Música só de áudio vira uma **tela escura com a letra** — sincronizada (a linha da vez em destaque e a próxima embaixo) ou, sem tempos, rolando devagar até o fim. Num vídeo dá pra ligar **Letra por cima** (faixa escura embaixo). Nessas músicas os botões de sincronia mexem na letra. Na aba Biblioteca, **✏ Editar…** busca de novo, cola ou edita.
- **✏ Editar…** na aba Biblioteca, pra qualquer música (do YouTube também): muda o nome e o artista, e quem já está esperando na fila ganha o nome novo (o histórico da noite fica como estava). Nas importadas também edita a letra, a letra por cima e a marca 🎤 karaokê.
- **Rolagem suave** nas listas, com **Velocidade da rolagem** nas Configurações (Bem devagar, Devagar, Normal, Rápida).
- **Estado do computador** no cabeçalho azul (só mostra, não mexe em nada): bateria (uma por bateria no Linux, com carregando/descarregando/parada; vermelha abaixo de 15% descarregando), o som da saída que o app usa (volume; 🔇 vermelho se estiver mudo) e o sinal do Wi-Fi (passe o mouse pra ver rede e qualidade). No Linux lê `/sys/class/power_supply`, `pactl` e `nmcli`; o que o computador não tem não aparece.
- **Atalhos**: Espaço = começar/pausar · ↑↓ = tom · N = pular · V = voz guia · P = próximos na TV · F12 = pânico.
- **Se atualiza sozinho**: quando sai versão nova aparece um aviso com "Atualizar agora".

### Novidades da versão 1.5
Recebe os vídeos do **[FurArte Separa](https://github.com/yoshirovr/furarte-separa)**: lá o botão **Mandar pro Karaokê** deixa o vídeo de karaokê (letra pintando sílaba por sílaba) numa pasta de entrada, e o Karaokê põe sozinho na biblioteca, já marcado 🎤, e avisa embaixo da janela. Funciona com o Karaokê aberto ou fechado (entra quando abrir).

### Novidades da versão 1.4
Pedidos do Paulo: a **fila não volta mais pro topo** quando muda a ordem (▲▼, arrastar, tom) — ela fica onde estava e só acompanha a linha que andou se ela sair da vista; e o painel **Próximos na TV** ganhou o **relógio** em cima e o **horário previsto** de cada pessoa.

### Novidades da versão 1.3
Os últimos pedidos do Paulo antes do grande dia: **música e artista separados** também nos vídeos do YouTube (a biblioteca ajuda a achar o lado do artista e o que está entre parênteses sai), campo **Artista** com ⇄ na hora de adicionar, o **artista na fila e na TV**, a **aba YouTube descarregada** depois de 5 minutos sem uso e um **vidro fosco** atrás dos ícones de bateria, som e Wi-Fi (pra ler bem quando as nuvens passam). As músicas que já estavam na biblioteca são arrumadas uma vez ao atualizar.

### Novidades da versão 1.2
Pedidos do Paulo: botão **✏ Editar…** na Biblioteca (pra todas as músicas), **vídeos de karaokê** reconhecidos na importação (sem letra por cima), **rolagem suave** com ajuste de velocidade e o **estado do computador** no topo (baterias, som e Wi-Fi), pensado pro Linux.

### Novidades da versão 1.1
Ideia do Paulo: **importar músicas do computador** (vídeo ou só áudio, arquivos ou pasta inteira) direto pra biblioteca, com **letra na TV** pras músicas sem vídeo de karaokê. A letra vem da internet na importação, anda junto com a música e dá pra editar na aba Biblioteca.

### Novidades da versão 1.0
A 1.0 fecha tudo o que foi pedido nas noites de teste: modo quiosque com PIN, sincronia da letra, trava do tom, alça ≡ na fila, próximos na TV, contagem pra começar, IA na placa de vídeo e os botões **Limpar fila** e **Nova noite** com desfazer.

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

### Modo quiosque no Linux
Pra um computador que só roda o karaokê, sem área de trabalho, usando o [cage](https://github.com/cage-kiosk/cage):
1. Abra o app normalmente uma vez, ligue **Modo quiosque** em ⚙ Configurações e, se quiser, defina um **PIN** (pedido pra sair e pra abrir as Configurações).
2. Instale o cage (`sudo apt install cage` / `sudo dnf install cage` / `sudo pacman -S cage`) e teste: `cage -- ~/FurArteKaraoke-x86_64.AppImage`. O app roda pelo XWayland (vem junto com o cage na maioria das distros). Quando o app fecha, o cage fecha junto.
3. Pra ligar o computador direto no karaokê: crie um usuário só pra isso, ligue o login automático dele no tty1 (`sudo systemctl edit getty@tty1` com as linhas `[Service]`, `ExecStart=` e `ExecStart=-/sbin/agetty --autologin USUARIO --noclear %I $TERM`) e ponha no fim do `~/.bash_profile` desse usuário:
   ```
   if [ -z "$WAYLAND_DISPLAY" ] && [ "$(tty)" = "/dev/tty1" ]; then
       exec cage -- ~/FurArteKaraoke-x86_64.AppImage
   fi
   ```
   Com o login automático, depois do **⏻ Sair** o app abre de novo sozinho. Pra mexer no sistema, use **Ctrl+Alt+F3** (outro terminal).
4. **Duas telas**: o app precisa ver o monitor do operador e a TV como telas separadas. Algumas versões do cage juntam tudo numa tela só; se acontecer (o karaokê não vai pra TV), use uma versão do cage com suporte a várias saídas e confira em Configurações → **Tela do karaokê**.
5. **Caixa de som Bluetooth**: pareie uma vez, logado com o usuário do quiosque, e marque como confiável: `bluetoothctl` → `scan on` → `pair XX:XX:…` → `trust XX:XX:…` → `connect XX:XX:…`. Depois ela reconecta sozinha quando liga; escolha a saída em Configurações → **Saída de som**.
6. **Esqueceu o PIN?** Em **Ctrl+Alt+F3**, apague o valor de `"pin_hash"` em `~/.local/share/FurArteKaraoke/config.json` (do usuário do quiosque), ou abra o app uma vez com `--sem-pin` (ex.: `cage -- ~/FurArteKaraoke-x86_64.AppImage --sem-pin`) e defina outro.
7. **Atualização**: quando o app se atualiza, o AppImage é trocado no mesmo lugar e o app fecha; no cage isso encerra a sessão e o login automático abre de novo já na versão nova.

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
- **Song and artist apart**: the video title ("Tim Maia - Gostava Tanto de Você (Karaoke)") becomes song + artist, without what's in parentheses. To find which side is the artist, the app looks at the channel name and the artists already in the library; with no clue it uses "Artist - Song" (KaraFun, which does it the other way round, is recognized). When adding you can fix the **Artist** (with suggestions from the library) or swap both with **⇄**, and the fix is saved in the library. The artist shows in the queue and on the TV (up next screen, bars and Up next panel).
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
- The **YouTube** tab is unloaded if nobody goes back to it within 5 minutes (frees memory and stops any sound there); going back reopens the same page.
- A **Library** tab with every downloaded song and a search bar (sort by most sung, newest or A–Z).
- **Mini preview** of the second screen, a **PANIC** button (F12) and **tonight's history** with export. Double-click a song in the history to queue it again, after adjusting the singer, title and key.
- **Up next on TV**: the video shrinks a little and the list of the next singers slides in from the right. On its own it only shows at the start of each song (time in Settings); the **📋 Up next on TV** button (or the P key) keeps it there all the time. A **clock** sits on top and each singer shows the **estimated time** of their turn (what's left of the current song + the songs before + about 45 s per change, or the Auto start time).
- **Key lock**: the song that is playing starts with its key locked (🔒 **Unlock key** in the Now panel), so nobody changes it by accident. It locks again on every song.
- **Lyrics sync**: if the lyrics are off from the singing, the **Lyrics late / Lyrics early** buttons fix it 0.05 s per click, saved for that song. If it happens on every song (TV or sound system lag), set the equipment sync in Settings.
- **Queue**: hold the **≡** handle and drag, or use ▲▼, to reorder (the rest of the row doesn't drag by accident); click the key to change it. Long titles wrap to up to 2 lines.
- **Kiosk mode** (Settings): full screen, boxes open inside the window, nothing opens the system browser or folders and the app only closes through the **⏻ Exit** button, which asks to confirm and for the (optional) PIN. See [Kiosk mode on Linux](#kiosk-mode-on-linux).
- **Clear queue / New night** (Settings, behind the PIN in kiosk mode): **Clear queue** removes every song from the queue (the one playing keeps going); **New night** clears the queue and tonight's history at once and offers to export the history first. Both can be **undone** for 20 s from a bar in the main window.
- **Import songs from the computer** (Settings → Library, behind the PIN in kiosk mode): pick files or a whole folder (with subfolders). Video (mp4, mkv, webm, avi, mov) or audio only (mp3, m4a, flac, ogg, wav, opus). Before importing, a list lets you check the song name and artist (from the file tags or an "Artist - Song" name), fix them and uncheck files. Only real media files get in (checked with ffmpeg; nothing is executed), and files already in the library come unchecked. Files are **copied** into the library and show up in search with 📁. Videos that **are already karaoke** (karaoke, playback or instrumental in the name) come marked 🎤: no lyrics are fetched and no lyrics on top. If the guess is wrong, just uncheck it.
- **Lyrics on the TV** for imported songs: the app fetches the lyrics online (LRCLIB) when importing. An audio-only song gets a **dark screen with the lyrics**, either synced (current line highlighted, next line below) or, without timings, scrolling slowly to the end. For a video you can turn on **Lyrics on top** (a dark band at the bottom). On these songs the sync buttons move the lyrics. In the Library tab, **✏ Edit…** searches again, pastes or edits.
- **✏ Edit…** in the Library tab, for any song (YouTube ones too): changes the name and artist, and people already waiting in the queue get the new name (tonight's history stays as it was). For imported songs it also edits the lyrics, lyrics on top and the 🎤 karaoke mark.
- **Smooth scrolling** in the lists, with **Scroll speed** in Settings (Very slow, Slow, Normal, Fast).
- **Computer status** in the blue header (display only, changes nothing): battery (one per battery on Linux, with charging/discharging/not charging; red below 15% while discharging), the sound of the output the app uses (volume; red 🔇 when muted) and the Wi-Fi signal (hover to see the network and quality). On Linux it reads `/sys/class/power_supply`, `pactl` and `nmcli`; whatever the computer doesn't have stays hidden.
- **Shortcuts**: Space = start/pause · ↑↓ = key · N = skip · V = guide vocals · P = up next on TV · F12 = panic.
- **Self-updating**: when a new version is out, a notice with "Update now" shows up.

### What's new in 1.5
Takes videos from **[FurArte Separa](https://github.com/yoshirovr/furarte-separa)**: its **Mandar pro Karaokê** button leaves the karaoke video (lyrics filling syllable by syllable) in an inbox folder, and Karaokê adds it to the library by itself, already flagged 🎤, with a notice at the bottom of the window. Works whether Karaokê is open or closed (it comes in when it opens).

### What's new in 1.4
Paulo's requests: the **queue no longer jumps to the top** when the order changes (▲▼, drag, key) — it stays put and only follows the moved row if it leaves the view; and the **Up next on TV** panel got a **clock** on top and each singer's **estimated time**.

### What's new in 1.3
Paulo's last requests before the big day: **song and artist apart** for YouTube videos too (the library helps find the artist's side and anything in parentheses goes away), an **Artist** field with ⇄ when adding, the **artist in the queue and on the TV**, the **YouTube tab unloaded** after 5 minutes unused and a **frosted glass** behind the battery, sound and Wi-Fi icons (easy to read when clouds pass by). Songs already in the library are fixed once when updating.

### What's new in 1.2
Paulo's requests: an **✏ Edit…** button in the Library (for every song), **karaoke videos** recognized when importing (no lyrics on top), **smooth scrolling** with a speed setting and the **computer status** at the top (batteries, sound and Wi-Fi), made with Linux in mind.

### What's new in 1.1
Paulo's idea: **import songs from the computer** (video or audio only, files or a whole folder) straight into the library, with **lyrics on the TV** for songs without a karaoke video. Lyrics are fetched when importing, follow the song and can be edited in the Library tab.

### What's new in 1.0
1.0 wraps up everything asked for during the test nights: kiosk mode with PIN, lyrics sync, key lock, the ≡ queue handle, up next on TV, the start countdown, AI on the graphics card and the **Clear queue** and **New night** buttons with undo.

### Download
Get the latest version from **[Releases](https://github.com/yoshirovr/furarte-karaoke/releases/latest)**:
- **Windows 10/11**: `FurArteKaraoke.exe`. On first run it downloads mpv, ffmpeg, yt-dlp and deno (~200 MB).
- **Linux**: `FurArteKaraoke-x86_64.AppImage`. Make it executable with `chmod +x` and run it. It needs a 2024+ distro (Ubuntu 24.04, Fedora 40…) and runs under XWayland on Wayland. The YouTube tab's browser runs without the graphics card (more stable; you can change it in Settings). If it closes by itself, send `furarte.log` and `furarte-crash.log` from `~/.local/share/FurArteKaraoke/` with the report.

### Kiosk mode on Linux
For a computer that only runs the karaoke, with no desktop, using [cage](https://github.com/cage-kiosk/cage):
1. Open the app normally once, turn on **Kiosk mode** in ⚙ Settings and, if you want, set a **PIN** (asked to exit and to open Settings).
2. Install cage (`sudo apt install cage` / `sudo dnf install cage` / `sudo pacman -S cage`) and test it: `cage -- ~/FurArteKaraoke-x86_64.AppImage`. The app runs through XWayland (shipped with cage on most distros). When the app closes, cage closes too.
3. To boot straight into the karaoke: create a user just for it, turn on its autologin on tty1 (`sudo systemctl edit getty@tty1` with the lines `[Service]`, `ExecStart=` and `ExecStart=-/sbin/agetty --autologin USER --noclear %I $TERM`) and add to the end of that user's `~/.bash_profile`:
   ```
   if [ -z "$WAYLAND_DISPLAY" ] && [ "$(tty)" = "/dev/tty1" ]; then
       exec cage -- ~/FurArteKaraoke-x86_64.AppImage
   fi
   ```
   With autologin, the app opens again by itself after **⏻ Exit**. To work on the system, use **Ctrl+Alt+F3** (another terminal).
4. **Two screens**: the app needs to see the operator's monitor and the TV as separate screens. Some cage versions merge everything into one screen; if that happens (the karaoke doesn't go to the TV), use a cage version with multi-output support and check Settings → **Karaoke screen**.
5. **Bluetooth speaker**: pair it once, logged in as the kiosk user, and mark it trusted: `bluetoothctl` → `scan on` → `pair XX:XX:…` → `trust XX:XX:…` → `connect XX:XX:…`. After that it reconnects by itself when turned on; pick the output in Settings → **Sound output**.
6. **Forgot the PIN?** On **Ctrl+Alt+F3**, clear the `"pin_hash"` value in `~/.local/share/FurArteKaraoke/config.json` (of the kiosk user), or start the app once with `--sem-pin` (e.g. `cage -- ~/FurArteKaraoke-x86_64.AppImage --sem-pin`) and set a new one.
7. **Updates**: when the app updates itself, the AppImage is replaced in place and the app closes; under cage that ends the session and autologin opens the new version.

### Run from source
```
pip install -r requirements.txt
python rodar.py
```

---

GPL-3.0 · Made by [yoshirovr](https://yoshirovr.com) for FurArte. Uses [mpv](https://mpv.io), [yt-dlp](https://github.com/yt-dlp/yt-dlp), [FFmpeg](https://ffmpeg.org), [Qt for Python](https://www.qt.io/qt-for-python), [ONNX Runtime](https://onnxruntime.ai), the UVR-MDX-NET-Inst_HQ_3 model from [Ultimate Vocal Remover](https://github.com/Anjok07/ultimatevocalremovergui) and the [Russo One](https://fonts.google.com/specimen/Russo+One) font (OFL).
