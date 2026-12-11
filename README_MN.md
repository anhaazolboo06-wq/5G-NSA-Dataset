# 5G NSA Python өгөгдөл боловсруулах код

## Фолдерын бүтэц
- `Dataset/raw/` — эх CSV файлуудаа энд хуулна.
- `Dataset/processed/` — цэвэрлэсэн dataset, handover event, статистик.
- `Results/graphs/` — RSRP, RSRQ, SINR графикууд.
- `main.py` — үндсэн скрипт.

## Ажиллуулах
```bash
python -m pip install -r requirements.txt
python main.py
```

## Анхаарах зүйл
`serving_cell_id` дараалсан хэмжилтүүдийн хооронд өөрчлөгдсөн тохиолдлыг
candidate handover event гэж тэмдэглэнэ. Энэ нь дангаараа бодит handover
амжилттай болсон гэдгийг батлахгүй. Судалгааны тайланд баталгаажуулах
аргачлал, өгөгдлийн хязгаарлалтыг тусгана.

Хэрэв CSV-ийн баганын нэр өөр бол `main.py` доторх `ALIASES` хэсэгт
өөрийн баганын нэрийг нэмнэ.
