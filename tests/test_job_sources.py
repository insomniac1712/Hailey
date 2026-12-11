import asyncio

import httpx

from app.integrations.job_sources.base import Board
from app.integrations.job_sources.greenhouse import GreenhouseSource
from app.integrations.job_sources.lever import LeverSource
from app.services.discovery import fetch_board


def run_fetch(source, payload, board):
    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(
            lambda request: httpx.Response(200, json=payload)
        )) as client:
            return await source.fetch(client, board)
    return asyncio.run(run())


def test_greenhouse_normalizes_and_skips_invalid_listing():
    board = Board(source="greenhouse", board="example", company="Example Inc")
    result = run_fetch(GreenhouseSource(), {"jobs": [{
        "id": 123, "title": "Engineer", "location": {"name": "Remote"},
        "content": "&lt;p&gt;Role&lt;/p&gt;", "absolute_url": "https://example.com/job/123",
        "updated_at": "2025-01-01T00:00:00Z",
    }, {"id": 2}]}, board)
    assert result.fetched == 2 and len(result.errors) == 1
    job = result.jobs[0]
    assert job.external_id == "123" and job.description == "<p>Role</p>"
    assert job.company == "Example Inc" and job.published_at is None


def test_lever_normalizes_all_description_sections():
    board = Board(source="lever", board="example", company="Example Inc", region="eu")
    result = run_fetch(LeverSource(), [{
        "id": "abc", "text": "Engineer", "categories": {"commitment": "Full-time"},
        "descriptionPlain": "Opening", "lists": [{"text": "Skills", "content": "<li>Python</li>"}],
        "additionalPlain": "Closing", "hostedUrl": "https://example.com/job",
        "applyUrl": "https://example.com/apply",
    }], board)
    job = result.jobs[0]
    assert "Python" in job.description and "Closing" in job.description
    assert job.employment_type == "Full-time" and job.location is None
    assert str(job.source_url) != str(job.apply_url)


def test_board_errors_include_rate_limit_timeout_and_malformed_data():
    async def run():
        board = Board(source="greenhouse", board="example", company="Example")
        for response, expected in [(httpx.Response(429), "HTTP 429"),
                                   (httpx.Response(200, json=[]), "invalid response")]:
            async with httpx.AsyncClient(transport=httpx.MockTransport(lambda request, response=response: response)) as client:
                result = await fetch_board(client, board)
                assert expected in result.errors[0]
        def timeout(request):
            raise httpx.ReadTimeout("timeout", request=request)
        async with httpx.AsyncClient(transport=httpx.MockTransport(timeout)) as client:
            result = await fetch_board(client, board)
            assert "timed out" in result.errors[0]
    asyncio.run(run())
