
import json

from langchain.tools import tool

from src.api.adzuna import search_adzuna_jobs


@tool
def search_jobs(
    query: str,
    location: str,
    results_per_page: int = 50,
    page: int = 1,
) -> str:
    """
    Search real job postings using the Adzuna Jobs API.

    Args:
        query: Job title or relevant search phrase.
        location: City, region or country to search.
        results_per_page: Number of results, maximum 50.
        page: Results page number, starting at 1.

    Returns:
        JSON string containing normalized job postings
        and pagination metadata.
    """

    result = search_adzuna_jobs(
        query=query,
        location=location,
        results_per_page=results_per_page,
        page=page,
    )

    return json.dumps(
        result,
        ensure_ascii=False,
    )
