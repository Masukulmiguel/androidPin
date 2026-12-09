# 🔐 Android PIN Remover

Programa Windows com interface gráfica para **remover PIN, padrão e senha do bloqueio de telemóveis Android sem formatar**.

Desenvolvido a partir do projeto [Android-PIN-Bruteforce](https://github.com/Masukulmiguel/Android-PIN-Bruteforce).

---

## 📥 Download

Descarregue **`AndroidPINRemover-Setup-1.0.0.exe`** na página [Releases](https://github.com/Masukulmiguel/androidPin/releases) e execute o instalador.

## ✨ Funcionalidades

- **Interface gráfica** em português — ligue o cabo USB e clique em um botão
- **Deteção automática** do telemóvel (marca, modelo, Android, estado da depuração USB)
- **Remoção de PIN** (3 a 6 dígitos) com listas otimizadas por ordem de probabilidade
- **Remoção de padrão** (desenho) — padrões comuns primeiro
- **Sem formatar** — o telemóvel mantém todos os dados
- **Cooldown automático** — espera os 30 s que o Android impõe após 5 tentativas erradas
- **Retoma automática** se o cabo for desligado e religado
- **Modo Root** — apaga o ficheiro da senha diretamente (requer root)
- **Registo em tempo real** com barra de progresso e tempo estimado (ETA)

## 📋 Requisitos

- Windows 10 ou 11 (64 bits)
- Telemóvel Android com **depuração USB ativa**
- Cabo USB

## 🚀 Como usar

1. **Instale** o programa com o instalador
2. **Ative a depuração USB** no telemóvel (Opções de programador → Depuração USB)
   - Se nunca ativou: Definições → Sobre o telefone → toque7 vezes em "Número de compilação"
3. **Ligue o telemóvel ao PC** com o cabo USB
4. Se o telemóvel pedir **"Permitir depuração USB?"**, toque em **Permitir**
   - Isto funciona mesmo com o ecrã bloqueado na maioria dos aparelhos
5. **Abra o Android PIN Remover** — o telemóvel deve aparecer como **"Autorizado"**
6. Escolha **PIN** (e o tamanho) ou **Padrão**
7. Clique **▶ INICIAR REMOÇÃO** e aguarde

> ⏱ Com um PIN de 4 dígitos, pode demorar até ~16 h no pior caso (lista completa). Na maioria dos casos o PIN correto aparece nas primeiras posições da lista otimizada e demora minutos.

## ⚠️ Limitações importantes

### Sem depuração USB
Um PC Windows **não consegue** remover o bloqueio sem depuração USB — a porta USB do PC só envia dados, não consegue emular um teclado (o método que não precisa de depuração exige um telemóvel Kali NetHunter + cabo OTG, veja o projeto original).

**Se o programa mostrar "Não autorizado":**
1. Veja o ecrã do telemóvel — deve aparecer "Permitir depuração USB?"
2. Toque em Permitir (pode ser preciso acordar o ecrã)
3. Clique em 🔄 Atualizar no programa

### Tentativas erradas
O Android bloqueia temporariamente após 5 tentativas erradas (30 s, depois aumenta). O programa espera automaticamente — **não desligue o cabo**.

### Root
O botão **"Remover bloqueio (Root)"** apaga o ficheiro da senha e reinicia o telemóvel. Só funciona se o telemóvel estiver com root ativo. É a forma mais rápida de remover a senha sem formatar.

## 🛠 Compilar a partir do código

```powershell
# Requisitos: Python3.15+, platform-tools na pasta do projeto
pip install -r requirements.txt
powershell -ExecutionPolicy Bypass -File build.ps1
# Resultado: dist\AndroidPINRemover.exe

# Instalador (requer Inno Setup6)
& "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe" installer.iss
# Resultado: installer_output\AndroidPINRemover-Setup-1.0.0.exe
```

## 📁 Estrutura

```
├── app/                    # Código-fonte da interface
│   ├── main.py             # Interface gráfica (CustomTkinter)
│   ├── adb_manager.py      # Comunicação ADB
│   ├── cracker.py          # Motor de remoção (PIN/padrão)
│   └── patterns.py         # Padrões comuns
├── tests/test_cracker.py   # Testes automatizados (17 testes)
├── platform-tools/         # ADB do Google (embutido no instalador)
├── optimised-pin-length-*.txt  # Listas de PIN otimizadas
├── build.ps1               # Script de compilação
├── installer.iss           # Script do instalador Windows
└── run.py                  # Ponto de entrada
```

## 🧪 Testes

```powershell
python -m unittest tests.test_cracker -v
```

17 testes cobrem: deteção de dispositivo, cooldown, fluxo de remoção, paragem, deteção do teclado PIN e listas de PIN.

## 📚 Créditos

- Projeto original: [urbanadventurer/Android-PIN-Bruteforce](https://github.com/urbanadventurer/Android-PIN-Bruteforce) por Andrew Horton
- Lista de PIN otimizada: Justin Engler & Paul Vines (iSEC Partners, DEF CON21)

## 📄 Licença

Ver repositório original para licença.
