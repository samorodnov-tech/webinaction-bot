# Картинка «Услуги и цены»

Обложка над разделом «Услуги» в боте. Бот берёт её по адресу `WEBAPP_URL/services.jpg`,
поэтому файл лежит в `webapp/` и выкладывается на Netlify вместе с Mini App.

Поменяли цены в `content.py` — поправьте цифры и в `services.html`, затем пересоберите картинку:

```bash
cd scripts/services_card
swift snap.swift "$PWD/services.html" "$PWD/services.png"
sips -Z 1920 -s format jpeg -s formatOptions 85 services.png --out ../../webapp/services.jpg
rm services.png
```

И заново загрузите папку `webapp` на Netlify. Telegram кэширует картинки по ссылке:
если в чате видна старая, добавьте к имени файла версию (`services-2.jpg`) и поменяйте её в `handlers/menu.py`.
