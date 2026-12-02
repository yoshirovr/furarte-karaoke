"""Textos da interface em português (padrão) e inglês."""
from __future__ import annotations

import locale

PT = {
    # arte da tela 2
    "arte_proximo": "Próximo(a)", "arte_microfone": "Pegue o microfone!", "arte_peca": "Peça sua música!",
    "overlay_cantando": "Cantando agora", "overlay_proximo": "Próximo:", "tom_original": "original",
    # janela principal
    "tab_busca": "Busca", "tab_youtube": "YouTube", "tab_historico": "Histórico da noite",
    "buscar": "Buscar", "buscar_dica": "Nome da música ou do artista…", "add_karaoke": "Procurar com “karaokê”",
    "buscando": "Buscando no YouTube…", "nada_achado": "Nada encontrado.", "ja_baixada": "baixada",
    "na_biblioteca": "Já baixadas", "no_youtube": "No YouTube",
    "adicionar": "Adicionar à fila", "som_navegador": "Som do navegador",
    "abrir_video": "Abra um vídeo pra adicionar",
    "fila": "Fila", "fila_vazia": "A fila está vazia. Busque uma música e adicione!",
    "agora": "Agora", "ninguem": "Ninguém cantando",
    "chamar": "Chamar próximo", "comecar": "Começar", "pausar": "Pausar", "continuar": "Continuar",
    "pular": "Pular", "recomecar": "Recomeçar", "panico": "PÂNICO", "voltar_video": "Voltar ao vídeo",
    "panico_dica": "Corta na hora pra tela de espera (F12)",
    "tom": "Tom", "volume": "Volume", "previa": "Tela do karaokê",
    "estado_baixando": "baixando {p}%", "estado_pronto": "pronto", "estado_erro": "erro no download",
    "estado_erro_ia": "erro ao tirar a voz", "estado_separando": "tirando a voz {p}%",
    "estado_separando_dica": "A IA está tirando a voz dessa música. Enquanto isso, a vez passa pro próximo que está pronto.",
    "voz": "Voz", "sem_voz_check": "Tirar a voz (IA)", "sem_voz_badge": "sem voz",
    "sem_voz_primeira": "Na primeira vez o app baixa o modelo de IA (~{mb} MB). Depois de baixar a música, leva uns minutos pra tirar a voz.",
    "sem_voz_demora": "Depois de baixar a música, leva uns minutos pra tirar a voz. A original continua guardada.",
    "sem_voz_ja_tem": "Essa música já tem a versão sem voz.",
    "sem_voz_indisponivel": "A remoção de voz não está disponível nesta versão do app.",
    "voz_guia": "Voz guia", "voz_guia_dica": "Liga a voz original por cima da versão sem voz (V)",
    "aviso_ia": "A IA ainda está tirando a voz da música de {nomes}. A vez passa pro próximo que está pronto.",
    "esperando_ia_botao": "Esperando a IA…",
    "remover": "Remover", "editar": "Editar…", "subir": "Subir", "descer": "Descer", "tentar_de_novo": "Tentar de novo",
    "anunciando": "Anunciando: {nome}", "tocando_internet": "Tocando direto da internet (ainda não terminou de baixar)",
    # adicionar
    "add_titulo": "Adicionar à fila", "participante": "Quem vai cantar", "musica": "Música",
    "ja_tem": "{nome} já tem {n} música(s) na fila.", "nome_vazio": "Digite o nome de quem vai cantar.",
    "pegando_info": "Pegando as informações do vídeo…",
    # histórico
    "hist_hora": "Hora", "hist_quem": "Quem", "hist_musica": "Música",
    "hist_dica": "Clique duas vezes numa música pra colocar na fila de novo.", "cantar_de_novo": "Cantar de novo",
    "tab_biblioteca": "Biblioteca", "bib_buscar": "Procurar nas músicas baixadas…",
    "bib_vazia": "Nenhuma música baixada ainda. Tudo que entra na fila fica guardado aqui.",
    "bib_info": "{n} música(s) baixada(s) · {tam} GB", "bib_achadas": "{n} de {total} música(s)",
    "bib_vezes": "cantada {n}x", "bib_remover": "Apagar", "bib_tocando": "Essa música está tocando agora.",
    "bib_remover_ok": "Apagar “{m}” da biblioteca? O vídeo baixado é apagado do computador.",
    "ordem_cantadas": "Mais cantadas", "ordem_recentes": "Mais recentes", "ordem_az": "A–Z",
    "tab_pessoas": "Pessoas", "pessoas_buscar": "Procurar pessoa…", "pessoa_cadastrar": "Cadastrar",
    "pessoa_nome": "Nome", "pessoa_cantou": "Músicas", "pessoa_ultima_vez": "Última vez",
    "pessoa_ultima_musica": "Última música", "pessoa_renomear": "Renomear",
    "pessoas_info": "{n} pessoa(s) cadastrada(s) · dois cliques pra renomear",
    "pessoa_nova": "Pessoa nova: vai ser cadastrada.",
    "pessoa_ja_existe": "{nome} já está cadastrado(a).",
    "pessoa_juntar": "Já existe “{b}”. Juntar “{a}” com “{b}”?",
    "pessoa_apagar_ok": "Tirar “{nome}” do cadastro? O histórico das noites continua igual.",
    "exportar": "Exportar…", "limpar_hist": "Limpar", "limpar_hist_ok": "Apagar o histórico desta noite?",
    "exportar_filtro": "Texto (*.txt);;Planilha (*.csv)",
    # config
    "config": "Configurações", "idioma": "Idioma", "auto": "Automático",
    "tela_karaoke": "Tela do karaokê", "janela_teste": "Janela (sem 2ª tela)",
    "saida_audio": "Saída de som", "qualidade": "Qualidade do vídeo",
    "biblioteca": "Biblioteca", "abrir_pasta": "Abrir pasta", "mudar_pasta": "Mudar pasta…",
    "limpar_bib": "Apagar tudo", "limpar_bib_ok": "Apagar todas as músicas baixadas ({tam})?",
    "som_tada": "Tocar “ta-dá” quando aparece o próximo", "marca_dagua": "Pata da FurArte no canto do vídeo",
    "seg_cantando": "Segundos da faixa “Cantando agora”", "seg_proximo": "Mostrar “Próximo” nos últimos (s)",
    "verificar_updates": "Avisar quando sair versão nova", "fechar": "Fechar",
    "reiniciar_idioma": "O idioma muda quando você abrir o app de novo.",
    # atualização
    "update_tem": "Nova versão {v} disponível!", "update_agora": "Atualizar agora", "update_novidades": "Novidades",
    "update_depois": "Depois", "update_baixando": "Baixando a versão {v}… {p}%",
    "update_fonte": "Você está rodando pelo código-fonte: baixe a versão nova no GitHub.",
    "update_erro": "Não deu pra atualizar: {e}",
    "update_ok": "Pronto! Abrindo a versão nova…",
    # dependências
    "deps_titulo": "Preparando o FurArte Karaokê",
    "deps_texto": "Na primeira vez o app baixa os programas que ele usa (player de vídeo, yt-dlp e ffmpeg).",
    "deps_baixando": "Baixando {x}…", "deps_erro": "Não deu pra baixar {x}: {e}",
    "deps_linux": "Instale o mpv e o ffmpeg pelo gerenciador de pacotes. Ex.: sudo apt install libmpv2 ffmpeg",
    "erro": "Ops", "sobre": "Sobre",
    "sair_ok": "Fechar o FurArte Karaokê? A fila fica salva.",
    "atalhos": "Atalhos: Espaço = começar/pausar · ↑↓ = tom · N = pular · V = voz guia · F12 = pânico",
}

EN = {
    "arte_proximo": "Up next", "arte_microfone": "Grab the mic!", "arte_peca": "Request your song!",
    "overlay_cantando": "Now singing", "overlay_proximo": "Next:", "tom_original": "original",
    "tab_busca": "Search", "tab_youtube": "YouTube", "tab_historico": "Tonight's history",
    "buscar": "Search", "buscar_dica": "Song or artist name…", "add_karaoke": "Search with “karaoke”",
    "buscando": "Searching YouTube…", "nada_achado": "Nothing found.", "ja_baixada": "downloaded",
    "na_biblioteca": "Already downloaded", "no_youtube": "On YouTube",
    "adicionar": "Add to queue", "som_navegador": "Browser sound",
    "abrir_video": "Open a video to add it",
    "fila": "Queue", "fila_vazia": "The queue is empty. Search for a song and add it!",
    "agora": "Now", "ninguem": "Nobody singing",
    "chamar": "Call next", "comecar": "Start", "pausar": "Pause", "continuar": "Resume",
    "pular": "Skip", "recomecar": "Restart", "panico": "PANIC", "voltar_video": "Back to video",
    "panico_dica": "Instantly cuts to the waiting screen (F12)",
    "tom": "Key", "volume": "Volume", "previa": "Karaoke screen",
    "estado_baixando": "downloading {p}%", "estado_pronto": "ready", "estado_erro": "download error",
    "estado_erro_ia": "vocal removal error", "estado_separando": "removing vocals {p}%",
    "estado_separando_dica": "The AI is removing the vocals from this song. Meanwhile, the next ready singer goes first.",
    "voz": "Vocals", "sem_voz_check": "Remove vocals (AI)", "sem_voz_badge": "no vocals",
    "sem_voz_primeira": "The first time, the app downloads the AI model (~{mb} MB). After the song downloads, removing the vocals takes a few minutes.",
    "sem_voz_demora": "After the song downloads, removing the vocals takes a few minutes. The original is kept too.",
    "sem_voz_ja_tem": "This song already has the no-vocals version.",
    "sem_voz_indisponivel": "Vocal removal isn't available in this version of the app.",
    "voz_guia": "Guide vocals", "voz_guia_dica": "Plays the original vocals over the no-vocals version (V)",
    "aviso_ia": "The AI is still removing the vocals from {nomes}'s song. The next ready singer goes first.",
    "esperando_ia_botao": "Waiting for the AI…",
    "remover": "Remove", "editar": "Edit…", "subir": "Move up", "descer": "Move down", "tentar_de_novo": "Try again",
    "anunciando": "Announcing: {nome}", "tocando_internet": "Playing straight from the internet (download not finished)",
    "add_titulo": "Add to queue", "participante": "Who's singing", "musica": "Song",
    "ja_tem": "{nome} already has {n} song(s) in the queue.", "nome_vazio": "Type the singer's name.",
    "pegando_info": "Getting video info…",
    "hist_hora": "Time", "hist_quem": "Who", "hist_musica": "Song",
    "hist_dica": "Double-click a song to put it back in the queue.", "cantar_de_novo": "Sing again",
    "tab_biblioteca": "Library", "bib_buscar": "Search downloaded songs…",
    "bib_vazia": "No downloaded songs yet. Everything added to the queue is kept here.",
    "bib_info": "{n} downloaded song(s) · {tam} GB", "bib_achadas": "{n} of {total} song(s)",
    "bib_vezes": "sung {n}x", "bib_remover": "Delete", "bib_tocando": "That song is playing right now.",
    "bib_remover_ok": "Delete “{m}” from the library? The downloaded video is removed from this computer.",
    "ordem_cantadas": "Most sung", "ordem_recentes": "Newest", "ordem_az": "A–Z",
    "tab_pessoas": "People", "pessoas_buscar": "Search people…", "pessoa_cadastrar": "Add person",
    "pessoa_nome": "Name", "pessoa_cantou": "Songs", "pessoa_ultima_vez": "Last time",
    "pessoa_ultima_musica": "Last song", "pessoa_renomear": "Rename",
    "pessoas_info": "{n} registered person(s) · double-click to rename",
    "pessoa_nova": "New person: will be registered.",
    "pessoa_ja_existe": "{nome} is already registered.",
    "pessoa_juntar": "“{b}” already exists. Merge “{a}” into “{b}”?",
    "pessoa_apagar_ok": "Remove “{nome}” from the list? Past nights' history stays the same.",
    "exportar": "Export…", "limpar_hist": "Clear", "limpar_hist_ok": "Delete tonight's history?",
    "exportar_filtro": "Text (*.txt);;Spreadsheet (*.csv)",
    "config": "Settings", "idioma": "Language", "auto": "Automatic",
    "tela_karaoke": "Karaoke screen", "janela_teste": "Window (no 2nd screen)",
    "saida_audio": "Sound output", "qualidade": "Video quality",
    "biblioteca": "Library", "abrir_pasta": "Open folder", "mudar_pasta": "Change folder…",
    "limpar_bib": "Delete all", "limpar_bib_ok": "Delete every downloaded song ({tam})?",
    "som_tada": "Play a “ta-da” when the next singer shows up", "marca_dagua": "FurArte paw in the video corner",
    "seg_cantando": "Seconds of the “Now singing” banner", "seg_proximo": "Show “Next” in the last (s)",
    "verificar_updates": "Tell me when a new version is out", "fechar": "Close",
    "reiniciar_idioma": "The language changes next time you open the app.",
    "update_tem": "New version {v} available!", "update_agora": "Update now", "update_novidades": "What's new",
    "update_depois": "Later", "update_baixando": "Downloading version {v}… {p}%",
    "update_fonte": "You're running from source: grab the new version on GitHub.",
    "update_erro": "Couldn't update: {e}",
    "update_ok": "Done! Opening the new version…",
    "deps_titulo": "Setting up FurArte Karaokê",
    "deps_texto": "On first run the app downloads the programs it uses (video player, yt-dlp and ffmpeg).",
    "deps_baixando": "Downloading {x}…", "deps_erro": "Couldn't download {x}: {e}",
    "deps_linux": "Install mpv and ffmpeg with your package manager, e.g. sudo apt install libmpv2 ffmpeg",
    "erro": "Oops", "sobre": "About",
    "sair_ok": "Close FurArte Karaokê? The queue stays saved.",
    "atalhos": "Shortcuts: Space = start/pause · ↑↓ = key · N = skip · V = guide vocals · F12 = panic",
}

_idioma = "pt"


def definir_idioma(cod: str) -> None:
    global _idioma
    if not cod:
        try:
            loc = (locale.getlocale()[0] or "") or (locale.getdefaultlocale()[0] or "")  # noqa
        except Exception:  # noqa: BLE001
            loc = ""
        cod = "pt" if loc.lower().startswith(("pt", "portuguese")) else "en"
    _idioma = "en" if cod == "en" else "pt"


def idioma() -> str:
    return _idioma


def t(chave: str, **kw) -> str:
    s = (EN if _idioma == "en" else PT).get(chave) or PT.get(chave, chave)
    return s.format(**kw) if kw else s
