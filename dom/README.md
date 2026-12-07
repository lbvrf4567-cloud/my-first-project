# Двухэтажный дом 11 × 9 м — DXF для AutoCAD

| Файл | Что внутри |
|---|---|
| `dom_2etazha.dxf` | 2D: планы 1 и 2 этажа, главный и боковой фасады, экспликация. Лист А3 «А3 Планы и фасады» (М 1:100) |
| `dom_2etazha_3d.dxf` | 3D-модель из MESH: стены с проёмами, перекрытия, лестница, крыша, крыльцо |
| `make_house.py` | Генератор (`pip install ezdxf shapely`, затем `python make_house.py`) |
| `preview/` | Превью, отрисованные из этих же DXF |

Единицы: 1 = 1 мм, формат DXF 2018. Открывать: AutoCAD → Открыть → тип файла DXF.
В 3D: `VSCURRENT` → Realistic, `3DORBIT`. Нужны солиды — `CONVTOSOLID`.
