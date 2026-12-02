# Ramão Cortes | Gestão de barbearia

Aplicativo de desktop em Python e CustomTkinter para organizar agenda, clientes, atendimentos, planos, pendências e fechamento. Esta versão tem histórico Git limpo, ícones neutros e não contém banco, configurações nem dados de um negócio real.

## Rodar a demonstração

Com Python instalado e uma versão compatível com o pacote sqlcipher3, execute no PowerShell a partir da raiz:

    python -m venv .venv
    .\.venv\Scripts\python.exe -m pip install -r requirements.txt
    .\.venv\Scripts\python.exe -m scripts.criar_banco_teste
    .\.venv\Scripts\python.exe -m scripts.executar_demo

O banco fictício fica separado em database/ramao_teste.db. Para estudar o fluxo, abra Agenda, selecione uma reserva e use Concluir; os dados seguem para a tela de atendimento, onde a cobrança é registrada ou marcada como pendente. Explore também Clientes, Planos e Fechamento. Use dados fictícios e não abra o WhatsApp durante a demonstração.

    .\.venv\Scripts\python.exe -m unittest discover -s tests -v

## Estrutura

- **app.py**: início do programa, abertura do banco e sessão.
- **screens/**: telas; agenda_screen.py, atendimento_screen.py e fechamento_screen.py implementam o fluxo de agenda a caixa.
- **database/**: db_manager.py concentra leitura e gravação; migrations.py evolui o esquema; sqlite_compat.py usa SQLCipher.
- **utils/**: autenticação, sessão, geração Pix e cópia de segurança.
- **plugins/whatsapp.py**: prepara texto e abre link no navegador quando a pessoa pede.
- **scripts/** e **tests/**: banco fictício isolado e testes.

## Dados, segurança e integrações

A aplicação local usa [SQLite](https://sqlite.org/docs.html) com [SQLCipher](https://www.zetetic.net/sqlcipher/) no fluxo de desbloqueio. O operador define a senha mestra; o PIN de colaborador é verificado separadamente. Backups são cópias locais; quando configuradas numa pasta sincronizada, o cliente de sincronização é quem as envia. Não há API de backup. A geração do QR Pix é local e não consulta um banco nem confirma o pagamento. O WhatsApp recebe telefone e texto somente se o operador abrir o link; o envio precisa ser feito no navegador.

Os ícones de interface desta demonstração foram substituídos por marcadores neutros. As fontes SVG de Lucide e o aviso de licença correspondente estão em icons/lucide/.

## English summary

A local barbershop management demo in Python and CustomTkinter. It illustrates appointments, services, payment records, and cash reconciliation using a separate fictional database.
