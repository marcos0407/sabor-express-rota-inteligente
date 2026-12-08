# Sementes do Amanhã | Gestão de Doações

Aplicação web simples para registrar doações e controlar o estoque da ONG. Foi pensada para uma equipe de aproximadamente 10 usuários e atendimento a 150 crianças. Os dados ficam em um banco SQLite no computador que executa o servidor.

## Funcionalidades

- Cadastro de produtos por categoria e unidade, com quantidade mínima para alerta.
- Cadastro de doadores.
- Registro de entradas com doador, validade e observações.
- Registro de saídas com baixa automática dos lotes mais próximos do vencimento (FIFO).
- Bloqueio de saída acima do estoque disponível e de lotes vencidos.
- Painel com resumo, alertas de estoque baixo, itens próximos do vencimento e últimas movimentações.
- Histórico filtrável e exportação de relatórios CSV.
- Exportação independente do inventário atual em CSV.

Categorias disponíveis: alimentos, roupas, higiene, material escolar, brinquedos e outros.

## Executar

Requer Python 3.10 ou superior. Não precisa instalar dependências.

```bash
python app.py
```

Abra `http://127.0.0.1:8000` no navegador. O banco é criado automaticamente em `data/ong_estoque.db`.

Por padrão, o servidor aceita conexões somente do próprio computador. Para uso por vários computadores na mesma rede, inicie com:

```bash
python app.py --host 0.0.0.0
```

Então acesse `http://IP-DO-COMPUTADOR:8000` nos demais dispositivos. Use somente em uma rede confiável: esta versão não possui login nem criptografia de tráfego e não deve ser exposta diretamente à internet. Faça cópias de segurança do arquivo `data/ong_estoque.db`.

## Testes

```bash
python -m unittest discover -s tests -v
```
