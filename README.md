# BuscaKi

Programa que procura links para baixar arquivos pelo nome e pela extensão.

## Requisitos

- Internet
- Python 3.10 ou mais novo
- O arquivo `BuscaKi.zip`

## Linux (Garuda, Linux Mint e Debian)

Com o zip na pasta de downloads, abra o terminal nessa pasta e rode:

```bash
python3 -m zipfile -e BuscaKi.zip BuscaKi
bash BuscaKi/instalar_linux.sh
```

O instalador pode pedir sua senha para instalar o Python e o Tk. No Garuda, nesse caso, ele também atualiza o sistema.

Depois, procure **BuscaKi** no menu de aplicativos.

## Windows

1. Instale o Python pelo site python.org. Marque **Add python.exe to PATH** e mantenha a opção **tcl/tk**.
2. Clique no zip com o botão direito e escolha **Extrair tudo**.
3. Na pasta extraída, dê dois cliques em `instalar_windows.bat`.
4. Se aparecer o SmartScreen, clique em **Mais informações** e **Executar assim mesmo**.

Abra o **BuscaKi** pela área de trabalho ou pelo menu Iniciar.

## Como usar

1. Digite o **nome** e a **extensão** (ex.: `apostila eletrônica` e `pdf`), ou marque **Buscar só pelo nome**.
2. Se quiser, informe o tamanho mínimo e máximo em MB ou GB.
3. Clique em **Buscar**.
4. Use **Anterior** e **Próxima** para navegar (10 resultados por página).
5. Clique em **Abrir** (navegador padrão) ou **Copiar**.

## Problemas comuns

| Problema | O que fazer |
|---|---|
| Poucos resultados | Use um nome mais curto e deixe o tamanho vazio |
| A busca falhou | Verifique a internet ou espere alguns minutos |
| Erro com `tkinter` no Linux | Garuda: `sudo pacman -Syu tk`. Mint/Debian: `sudo apt install python3-tk` |
| Abre o navegador errado | Mude o navegador padrão nas configurações do sistema |

## Atualizar

Extraia o novo zip e rode o instalador outra vez.

## Desinstalar

Linux:

```bash
rm -rf ~/.local/share/buscaki ~/.local/share/applications/buscaki.desktop
```

Windows: apague a pasta `%LOCALAPPDATA%\BuscaKi` e os atalhos **BuscaKi**.

## Segurança

Baixe programas e drivers de preferência em sites oficiais e passe um antivírus nos demais.
