# Работа с интерфейсом

Все страницы используют `templates/base.html`. Основные стили находятся в
`static/css/style.css`, скрипты в `static/js/app.js`. Подключайте их через
`url_for` в базовом шаблоне.

После изменений шаблонов, CSS или JavaScript запустите
`python tools/visual_review.py` из корня проекта. Нужен Chrome или Edge.
Изучите `artifacts/visual/report.json` и `artifacts/visual/desktop-mobile.png`.
Проверьте читаемость, обрезанный текст, навигацию и обе темы.
Если доступен агент `visual_reviewer`, поручите ему независимую проверку
снимка и отчёта. Исправьте найденные проблемы и повторите проверку.
