# Автоконвейер коротких вертикальных роликов

Конвейер превращает `script.json` в готовый вертикальный ролик 9:16: озвучка, кадры, сборка с субтитрами и музыкой, обложка и загрузка. Здесь лежит публичная обезличенная версия рабочего проекта: те же стадии и та же логика таймингов, но **демо запускается без ключей, без видеокарты и без интернета**. Сюжет вымышленный («Курьер-робот потерял посылку»).

## Что внутри

```mermaid
flowchart LR
    S[script.json] --> A[1 script<br/>проверка сценария]
    A --> B[2 tts<br/>озвучка по репликам]
    B --> C[timeline<br/>тайминги слов, субтитры, план кадров]
    C --> D[3 frames<br/>фон + персонаж + камера]
    D --> E[4 assemble<br/>ffmpeg: видео + голос + музыка]
    E --> F[5 thumbnail<br/>обложка]
    E --> G[6 upload<br/>YouTube Data API]
```

| Стадия | Модуль | DEMO (по умолчанию) | В проде |
|---|---|---|---|
| 1 script | `src/vpipe/script.py` | проверка JSON, нумерация реплик | то же |
| 2 tts | `tts.py`, `audio.py` | заглушка: тон на каждый слог, длина считается по слогам | ElevenLabs с таймкодами по символам (`ElevenLabsTTS`) |
| тайминги | `timing.py`, `timeline.py` | чистые функции: слова, субтитры, план кадров | то же, но слова берутся из выравнивания сервиса |
| 3 frames | `frames.py`, `draw.py` | процедурный фон и робот на Pillow | фоны от локального ComfyUI/Flux (`backgrounds_comfyui`), герой на Skia |
| 4 assemble | `assemble.py` | кадры идут в ffmpeg по трубе, `amix` + `alimiter` | то же, музыка подбирается под ролик |
| 5 thumbnail | `thumbnail.py` | кадр из самого яркого момента + крупный заголовок | key-art от Flux + текст |
| 6 upload | `upload.py` | dry-run: печатает запрос, ничего не отправляет | YouTube Data API v3, resumable upload |

## Запуск за минуту

Нужны Python 3.10+, ffmpeg в PATH и `pip install -r requirements.txt` (Pillow, numpy).

```
py -X utf8 run.py demo/script.json
```

В `demo/out/` появятся `demo.mp4` (9:16, 720x1280, 24 к/с, субтитры вшиты), `thumbnail.png`, `subtitles.srt`, `voice.wav`, `music.wav` и `upload_request.json` (запрос, который ушёл бы в YouTube; токен скрыт). На обычном ноутбуке сборка идёт около минуты, почти всё время уходит на кадры. Готовый пример лежит в `demo/example.mp4`.

Тесты (без сети и ключей):

```
py -X utf8 -m unittest discover -s tests -v
```

## Как включить настоящие сервисы

1. Скопируйте `config.example.json` в `config.json` (он в `.gitignore`), поставьте `"mode": "prod"`.
2. Озвучка: `"tts.provider": "elevenlabs"`, ключ в переменной окружения `ELEVENLABS_API_KEY`, id голосов и модели впишите вместо `VOICE_ID_PLACEHOLDER` и `MODEL_ID_PLACEHOLDER`.
3. Фоны: `"frames.backend": "comfyui"`, адрес сервера и файл workflow (экспорт из ComfyUI в формате API; узлы с заголовками `PROMPT`, `SEED`, `SIZE` подменяются на каждую сцену).
4. Загрузка: `"upload.dry_run": false` и токен доступа в переменной `VP_YT_ACCESS_TOKEN`. Получение и обновление токена в репозиторий не входит.

Адаптеры прода (ElevenLabs, ComfyUI, загрузка) написаны по документации API и в этом репозитории **не запускались**: без ключей и сервера их нечем проверить. Тесты покрывают построение запросов и чистую логику.

## Цифры

- Оригинал: 24 модуля Python и около 15 000 строк (15 054 строки в 24 файлах `.py` папки движка, считал построчно; среди файлов есть резервные копии модулей).
- Оригинал: новый кадр каждые 2–3 секунды.
- Эта публичная версия: 13 файлов и 1 224 строки в `src/vpipe`, 34 теста (5 файлов в `tests/`, строки считал построчно).
- Демо-ролик: 15 реплик, 4 сцены, 31 кадр по 2–3 с, длительность и размер печатает `run.py` и проверяет `ffprobe`.

Других цифр здесь нет: рабочая статистика канала не публикуется.

## Устройство

- **Тайминги** (`timing.py`) не знают про файлы и сеть: длина реплики по слогам и паузам, слова по долям длины, разбиение на субтитры не длиннее двух строк по 22 знака, план кадров по 2–3 с (окна кадров точно покрывают весь ролик, соседние камеры различаются), экспорт SRT.
- **Единая шкала времени.** Провайдер озвучки отдаёт только клипы. Всё остальное (сдвиги, субтитры, смены кадров) считается из их длительностей, поэтому замена заглушки на настоящий голос не трогает остальной код.
- **Звук.** Голос и музыка сводятся `amix` с `normalize=0` и `alimiter`; автонормализаторы и сайдчейн не используются (тест следит за этим).
- **Камера.** Фон рисуется на 30% больше кадра, «операторские» наезды и панорамы режут из него окно.

## English

A pipeline that turns `script.json` into a finished 9:16 short: voice-over, frames, assembly with burned-in subtitles and music, a thumbnail and a YouTube upload. This is an anonymised public version of a production project. The demo runs with **no API keys, no GPU and no network**: the voice is a syllable-tone placeholder, frames are drawn procedurally with Pillow, and the upload is a dry run that prints the request.

```
pip install -r requirements.txt     # Pillow, numpy; ffmpeg must be on PATH
py -X utf8 run.py demo/script.json  # writes demo/out/demo.mp4, thumbnail.png, subtitles.srt
py -X utf8 -m unittest discover -s tests
```

In production the placeholders are replaced by ElevenLabs (speech with character-level alignment), a local ComfyUI/Flux server (backgrounds) and the YouTube Data API v3 (resumable upload). Those adapters follow the vendors' docs but were not run here for lack of keys and a server. Original project: 24 Python modules, about 15,000 lines (15,054 counted), a new shot every 2-3 seconds. This repo: 1,224 lines in `src/vpipe`, 34 tests.

MIT license.
