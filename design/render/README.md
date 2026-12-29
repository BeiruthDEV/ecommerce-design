# Fontes das ilustrações

Os cinco produtos são modelos originais, escritos em Python para o Blender (`bpy` 5.3, Cycles). Nada aqui veio de banco de imagens nem de modelo pronto. São ilustrações: não retratam um produto que exista.

| Arquivo | Gera |
| --- | --- |
| `lib.py` | Modelos, materiais e luz. Unidade: 1 = 1 cm |
| `wall.py` | Papel de parede das telas (`python wall.py design/render`), necessário antes dos outros |
| `stack.py` | Camadas isométricas da pilha: cada peça solta e em contato com as de cima |
| `scenes.py` | Cenas da vitrine |
| `film.py`, `film_extra.py` | Quadros da cena do headset: 56 espaçados por igual e outros onde a câmera anda mais rápido |
| `export.py` | Converte os PNG em WebP para `frontend/src/assets` |

```bash
python design/render/export.py <pasta dos renders> frontend/src/assets
```

O verde de fundo dos quadros está fixo em `export.py` (`GREEN`) e precisa ser o mesmo de `--green` em `frontend/src/styles.css`. O foco do recorte de celular (`FOCUS`) precisa ser o mesmo de `PORTRAIT` em `HeadsetFilm.tsx`.
