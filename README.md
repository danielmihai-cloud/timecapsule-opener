# timecapsule-opener

Lambda-функция `timecapsule-dev-opener` приложения [TimeCapsule](https://github.com/danielmihai-cloud/timecapsule)
(Cloud Computing, ЛР7). Раз в минуту её запускает EventBridge Scheduler (`timecapsule-dev-open-capsules`), и она
открывает капсулы, время которых наступило. Раньше капсулы открывал веб-сервер в начале каждого запроса.

Функция выполняет один оператор `UPDATE … RETURNING`: он возвращает только те строки, которые изменил сам, поэтому
капсула не откроется и не попадёт в ответ дважды, даже если запуски наложатся.

Сама функция ничего не публикует. Планировщик вызывает её асинхронно, и служба Lambda отправляет запись о вызове в
тему SNS `timecapsule-dev-events` (назначение для успешных вызовов). Поле `responsePayload` записи — то, что вернула
функция:

```json
{"event": "capsule.opened", "version": 1, "count": 1,
 "capsules": [{"capsuleId": 42, "userId": 7, "title": "Letter to myself", "recipient": "friend@example.com"}]}
```

Поле `count` нужно фильтру подписки на почту: запись приходит каждую минуту, но на почту должны попадать только
записи с `count` > 0. Формат записи: [docs/events.md](https://github.com/danielmihai-cloud/timecapsule/blob/main/docs/events.md).

## Переменные окружения

`DB_HOST`, `DB_PORT`, `DB_DATABASE`, `DB_USERNAME`, `DB_PASSWORD`. Ключей доступа AWS в коде нет: функция работает
под ролью `timecapsule-dev-opener-role` в приватных подсетях VPC приложения.

## Сборка

```bash
./build.sh   # создаёт function.zip: lambda_function.py + pg8000
```

Среда выполнения: Python 3.12, обработчик `lambda_function.lambda_handler`. Zip-пакет и библиотеки в репозиторий не
добавляются (`.gitignore`).

## Проверка

```bash
pip install -r requirements.txt pytest && python -m pytest tests
```
