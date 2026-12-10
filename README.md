# Автоконвейер коротких вертикальных роликов

Конвейер превращает `script.json` в готовый вертикальный ролик 9:16: озвучка, кадры, сборка с субтитрами и музыкой, обложка и загрузка. Код этой витрины переписан с нуля как публичная реализация той же архитектуры, что и у продакшен-конвейера (24 файла, около 15 000 строк). Это не сам продакшен-код: в репозиторий не попали ни его модули, ни ключи, ни сценарии и картинки реального канала. **Демо запускается без ключей, без видеокарты и без интернета.** Сюжет вымышленный («Курьер-робот потерял посылку»).

> **Про голос.** В демо-ролике голос — встроенный синтезатор Windows (System.Speech, «Microsoft Irina Desktop», ru-RU), у диспетчера и робота разная высота. На системе без него остаётся тональная заглушка. В продакшене озвучка — ElevenLabs.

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
| 2 tts | `tts.py`, `audio.py` | встроенный синтезатор Windows через PowerShell (`SapiTTS`), на других ОС тональная заглушка (`DemoTTS`) | ElevenLabs с таймкодами по символам (`ElevenLabsTTS`) |
| тайминги | `timing.py`, `timeline.py` | чистые функции: слова, субтитры, план кадров | то же, но слова берутся из выравнивания сервиса |
| 3 frames | `frames.py`, `draw.py` | процедурный фон и робот на Pillow | фоны от локального ComfyUI/Flux (`backgrounds_comfyui`), герой на Skia |
| 4 assemble | `assemble.py` | кадры идут в ffmpeg по трубе, `amix` + `alimiter` | то же, музыка подбирается под ролик |
| 5 thumbnail | `thumbnail.py` | кадр из самого яркого момента + крупный заголовок | key-art от Flux + текст |
| 6 upload | `upload.py` | dry-run: печатает запрос, ничего не отправляет | YouTube Data API v3, resumable upload |

## Запуск за минуту

Нужны Windows (для живого голоса; на других ОС демо соберётся с тональной заглушкой), Python 3.10+, ffmpeg в PATH и `pip install -r requirements.txt` (Pillow, numpy).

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
- Эта публичная версия: 13 файлов и 1 347 строк в `src/vpipe`, 41 тест (строки считал построчно по файлам, тесты по `unittest`).
- Демо-ролик: 13 реплик, 4 сцены, 30 кадров по 1,8–3 с, 73,3 с, 4,5 МБ (длительность и размер печатает `run.py`, проверено `ffprobe`).

Других цифр здесь нет: рабочая статистика канала не публикуется.

## Устройство

- **Тайминги** (`timing.py`) не знают про файлы и сеть: длина реплики по слогам и паузам, слова по долям длины, разбиение на субтитры не длиннее двух строк по 22 знака, план кадров по 2–3 с (окна кадров точно покрывают весь ролик, соседние камеры различаются), экспорт SRT.
- **Единая шкала времени.** Провайдер озвучки отдаёт только клипы. Всё остальное (сдвиги, субтитры, смены кадров) считается из реальной длины wav (тишина по краям обрезается), поэтому замена синтезатора на ElevenLabs не трогает остальной код. Порядок выбора голоса: ElevenLabs (режим `prod` и ключ) → Windows → тональная заглушка; в режиме `demo` платный сервис не вызывается никогда.
- **Звук.** Голос и музыка сводятся `amix` с `normalize=0` и `alimiter`; автонормализаторы и сайдчейн не используются (тест следит за этим).
- **Камера.** Фон рисуется на 30% больше кадра, «операторские» наезды и панорамы режут из него окно.

## English

A pipeline that turns `script.json` into a finished 9:16 short: voice-over, frames, assembly with burned-in subtitles and music, a thumbnail and a YouTube upload. The code here is a from-scratch public implementation of the same architecture as the production pipeline (24 files, about 15,000 lines); it is not the production code itself. The demo runs with **no API keys, no GPU and no network**: the voice is the built-in Windows synthesizer (System.Speech, Microsoft Irina Desktop; a tone placeholder on other systems), frames are drawn procedurally with Pillow, and the upload is a dry run that prints the request. In production the voice is ElevenLabs.

```
pip install -r requirements.txt     # Pillow, numpy; ffmpeg must be on PATH
py -X utf8 run.py demo/script.json  # writes demo/out/demo.mp4, thumbnail.png, subtitles.srt
py -X utf8 -m unittest discover -s tests
```

In production the demo stand-ins are replaced by ElevenLabs (speech with character-level alignment), a local ComfyUI/Flux server (backgrounds) and the YouTube Data API v3 (resumable upload). Those adapters follow the vendors' docs but were not run here for lack of keys and a server. Original project: 24 Python modules, about 15,000 lines (15,054 counted), a new shot every 2-3 seconds. This repo: 1,347 lines in `src/vpipe`, 41 tests.

MIT license.
