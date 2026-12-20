# PicShare

Лента иллюстраций на Flask и SQLite. В приложении доступны лайки, подписки, репосты, профили и переключение темы.

## Локальный запуск на Windows

Откройте папку проекта в VS Code и выполните в терминале PowerShell

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Чтобы заполнить локальную базу демонстрационными данными, выполните

```powershell
.\.venv\Scripts\python.exe seed_demo.py
```

Введите пароль для новых демо-аккаунтов. Скрипт добавляет 24 аккаунта, 48 иллюстраций, подписки, лайки и репосты. Повторный запуск не дублирует данные. Уже созданные пароли не меняются. Для входа используйте `demo01@picshare.example` и пароль, который вы ввели при первом запуске.

Запустите приложение

```powershell
$env:SECRET_KEY = [guid]::NewGuid().ToString()
.\.venv\Scripts\python.exe main.py
```

Откройте http://127.0.0.1:5000. Для остановки нажмите Ctrl+C.

Изображения, загруженные через форму, по умолчанию сохраняются в `static/uploads`. Для использования Cloudinary задайте переменные окружения `CLOUDINARY_CLOUD_NAME`, `CLOUDINARY_API_KEY` и `CLOUDINARY_API_SECRET`.

Демонстрационные аккаунты предназначены для локального просмотра. Скрипт записывает данные в базу, указанную в `DATABASE_PATH` или `db/data.db` по умолчанию.
