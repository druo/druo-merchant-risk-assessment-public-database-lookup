"""RUES guided tour: the lookup must work whether the tour shows up or not.

RUES started showing a driver.js guided tour ("Buscar 1/4") on the results page.
Its overlay covers the page and swallows the click on "Ver información", so every
CO lookup waited out Playwright's 30s and came back as "Timeout al consultar RUES".

These tests drive a real Chromium against a local page that copies what driver.js
does: a full-screen overlay, `pointer-events: none` on everything while the tour is
active, and a popover with an X. No network.
"""

from __future__ import annotations

from contextlib import asynccontextmanager
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from playwright.async_api import TimeoutError as PlaywrightTimeout
from playwright.async_api import async_playwright

from app.services import co_rues_service
from app.services.co_rues_service import CoRuesService, dismiss_guided_tour_when_shown

RESULTS_PAGE = """
<html><head><style>
  .driver-active * { pointer-events: none; }
  .driver-active .driver-popover, .driver-active .driver-popover * { pointer-events: auto; }
  .driver-overlay { position: fixed; top: 0; left: 0; width: 100vw; height: 100vh; z-index: 10000; }
  .driver-popover { position: fixed; top: 10px; right: 10px; z-index: 10001; background: #fff; }
</style></head>
<body>
  <div class="card-result">
    <a class="text-end pe-2" href="#" onclick="document.title = 'detalle'; return false;">Ver información</a>
  </div>
  <script>
    window.tourClosed = 0;
    window.escapeCloses = true;
    function destroyTour() {
      document.body.classList.remove('driver-active');
      document.querySelectorAll('.driver-overlay, .driver-popover').forEach(e => e.remove());
      window.tourClosed += 1;
    }
    function showTour(withCloseButton) {
      document.body.classList.add('driver-active');
      const overlay = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
      overlay.setAttribute('class', 'driver-overlay');
      overlay.setAttribute('viewBox', '0 0 100 100');
      overlay.innerHTML = '<path d="M0,0L100,0L100,100L0,100Z" fill="rgba(0,0,0,.5)"></path>';
      document.body.appendChild(overlay);
      const popover = document.createElement('div');
      popover.className = 'driver-popover';
      popover.innerHTML = '<p>Buscar 1/4</p>';
      if (withCloseButton) {
        const close = document.createElement('button');
        close.className = 'driver-popover-close-btn';
        close.textContent = 'x';
        close.onclick = destroyTour;
        popover.appendChild(close);
      }
      document.body.appendChild(popover);
    }
    document.addEventListener('keydown', e => {
      if (window.escapeCloses && e.key === 'Escape' && document.querySelector('.driver-overlay')) destroyTour();
    });
  </script>
</body></html>
"""

DETAIL_LINK = "div.card-result a.text-end.pe-2"


@asynccontextmanager
async def results_page():
    """A real Chromium page loaded with the fake RUES results page."""
    async with async_playwright() as pw:
        try:
            browser = await pw.chromium.launch(headless=True, channel="chromium")
        except Exception as exc:  # browser binaries not installed on this machine
            pytest.skip(f"Chromium not available (playwright install chromium): {exc}")
        try:
            page = await browser.new_page()
            await page.set_content(RESULTS_PAGE)
            yield page
        finally:
            await browser.close()


async def tour_closed(page) -> int:
    return await page.evaluate("window.tourClosed")


@pytest.mark.asyncio
class TestTourInTheBrowser:
    async def test_fixture_tour_really_blocks_the_click(self):
        """Control: without the fix the click never lands, as in production."""
        async with results_page() as page:
            await page.evaluate("showTour(true)")
            with pytest.raises(PlaywrightTimeout):
                await page.click(DETAIL_LINK, timeout=2000)
            assert await page.title() != "detalle"

    async def test_tour_on_load_is_closed_and_the_click_goes_through(self):
        async with results_page() as page:
            await page.evaluate("showTour(true)")
            await dismiss_guided_tour_when_shown(page)

            await page.click(DETAIL_LINK, timeout=5000)

            assert await page.title() == "detalle"
            assert await tour_closed(page) == 1

    async def test_no_tour_the_click_goes_through_untouched(self):
        async with results_page() as page:
            await dismiss_guided_tour_when_shown(page)

            await page.click(DETAIL_LINK, timeout=5000)

            assert await page.title() == "detalle"
            assert await tour_closed(page) == 0

    async def test_tour_that_shows_up_late_is_closed(self):
        async with results_page() as page:
            await dismiss_guided_tour_when_shown(page)
            await page.evaluate("setTimeout(() => showTour(true), 200)")
            # Not wait_for_selector: Playwright runs the handler there too and would
            # close the tour before the click this test is about.
            await page.evaluate("new Promise(r => setTimeout(r, 400))")
            assert await page.evaluate("document.querySelector('.driver-overlay') !== null")

            await page.click(DETAIL_LINK, timeout=5000)

            assert await page.title() == "detalle"
            assert await tour_closed(page) == 1

    async def test_tour_on_a_second_search_is_closed_too(self):
        """The 10-digit fallback loads a new results page on the same tab."""
        async with results_page() as page:
            await dismiss_guided_tour_when_shown(page)
            await page.click(DETAIL_LINK, timeout=5000)

            await page.set_content(RESULTS_PAGE)
            await page.evaluate("showTour(true)")
            await page.click(DETAIL_LINK, timeout=5000)

            assert await page.title() == "detalle"
            assert await tour_closed(page) == 1

    async def test_tour_that_ignores_escape_is_closed_with_its_x(self):
        async with results_page() as page:
            await page.evaluate("window.escapeCloses = false; showTour(true)")
            await dismiss_guided_tour_when_shown(page)

            await page.click(DETAIL_LINK, timeout=5000)

            assert await page.title() == "detalle"
            assert await tour_closed(page) == 1

    async def test_tour_without_close_button_is_closed_with_escape(self):
        async with results_page() as page:
            await page.evaluate("showTour(false)")
            await dismiss_guided_tour_when_shown(page)

            await page.click(DETAIL_LINK, timeout=5000)

            assert await page.title() == "detalle"
            assert await tour_closed(page) == 1


@pytest.mark.asyncio
async def test_lookup_watches_for_the_tour_before_searching():
    page = MagicMock()
    page.add_locator_handler = AsyncMock()
    context = MagicMock()
    context.new_page = AsyncMock(return_value=page)
    context.close = AsyncMock()
    browser = MagicMock()
    browser.new_context = AsyncMock(return_value=context)

    service = CoRuesService()
    handler_installed_before_search = []

    async def fake_do_lookup(pg, tax_id, timeout, errors):
        handler_installed_before_search.append(pg.add_locator_handler.await_count == 1)
        return service._empty_response(tax_id, errors)

    service._do_lookup = fake_do_lookup
    with patch.object(co_rues_service, "get_browser", AsyncMock(return_value=browser)):
        await service.lookup("900123456")

    assert handler_installed_before_search == [True]
    page.locator.assert_any_call(co_rues_service.TOUR_OVERLAY_SELECTOR)
