"""Local Shiny application. Keep per-browser replay state out of global scope."""

import asyncio
import logging

from .data import KEYS
from .views import assets, page


class Playback:
    """A reveal must refer to the last successful request in this session."""

    def __init__(self, bundle, predict=None):
        self.bundle = bundle
        self.predict = predict
        self.current = None
        self.busy = False

    async def handle(self, request):
        if type(request) is not dict or self.busy:
            return None
        key, number, action = (request.get(k) for k in ("key", "id", "action"))
        if key not in KEYS or type(number) is not int or action not in ("play", "live", "reveal"):
            return None
        reply = dict(key=key, id=number, action=action)
        if action == "reveal":
            if self.current != (key, number):
                return None
            return {**reply, **self.bundle.followup(key)}

        self.busy = True
        self.current = None
        try:
            if action == "live":
                if not self.predict:
                    return dict(**reply, error=True)
                prediction = await asyncio.to_thread(self.predict, key)
                reply.update(grids=prediction["grids"], seconds=prediction["seconds"])
            else:
                reply["grids"] = self.bundle.cases[key]["grids"]
            self.current = (key, number)
        except Exception:
            logging.exception("Could not complete the selected prediction")
            reply["error"] = True
        finally:
            self.busy = False
        return reply


def make_app(bundle, predict=None):
    from shiny import App, reactive, ui

    css, js = assets(bundle)
    body = page(bundle, live=predict is not None)
    app_ui = ui.page_fluid(
        ui.tags.head(
            ui.tags.meta(name="viewport", content="width=device-width, initial-scale=1"),
            ui.tags.style(css),
        ),
        ui.HTML(body),
        ui.tags.script(ui.HTML(js)),
        title="ImmunoSTATE | 合成示例" if bundle.synthetic else "ImmunoSTATE | 供体预测",
        lang="zh-CN",
    )

    def server(input, output, session):
        state = Playback(bundle, predict)

        @reactive.effect
        @reactive.event(input.command)
        async def handle():
            result = await state.handle(input.command())
            if result is not None:
                await session.send_custom_message("forecast", result)

    return App(app_ui, server)
