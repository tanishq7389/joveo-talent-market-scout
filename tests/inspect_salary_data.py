
from src.api.adzuna import search_adzuna_jobs

response = search_adzuna_jobs(
    query="Software Engineer",
    location="Austin, Texas, USA",
    results_per_page=5,
    page=1,
)

print("\nResponse type:", type(response).__name__)

# Handle the API response structure.
if isinstance(response, dict):
    print("Response keys:", list(response.keys()))
    jobs = response.get("jobs", [])
else:
    jobs = response

print(f"\nJobs returned: {len(jobs)}")

for index, job in enumerate(jobs[:5], start=1):
    print(f"\n--- Job {index} ---")

    for field in [
        "salary_min",
        "salary_max",
        "salary_currency",
        "salary_is_predicted",
    ]:
        value = job.get(field)
        print(f"{field}: {value!r} (type: {type(value).__name__})")
