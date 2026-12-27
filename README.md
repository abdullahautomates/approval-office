# Approval Office

One manager can review 10 requests a day. The team sends 9. The pile still grows.

I built this office to find out how a team of 24 can get answers faster without letting mistakes through. It's written in Python with [Mesa](https://github.com/mesa/mesa), a library for simulating people who follow simple rules. You can try different approval rules and watch a full working year play back in 3D.

![The 3D office on day 157, with 73 requests piled up in front of the manager](docs/office.png)

## Why the pile grows

The manager is away 1 day in 10, which brings the real average down from 10 reviews a day to 9. That's as many as the team sends, so there's no spare time left to clear what piles up on a day off.

## What I tried

Each rule ran for 200 simulated years, and every rule faced the same 200 years of requests. 1 request in 10 is a mistake that should get a no.

| Rule | Average wait | Mistakes missed per year |
|---|---|---|
| The manager checks everything | 3.23 days | 0 |
| Instant yes for the smallest 25% | 0.33 days | 54 |
| Earned trust | 0.16 days | 1.7 |
| Earned trust, plus a backup when the manager is away | 0.05 days | 0.5 |
| A second manager | 0.05 days | 0 |

A second manager works best, but it takes another full-time person. Earned trust with a backup is just as quick and misses about one mistake every two years.

## How earned trust works

Every type of request, such as meals, parking or software, has its own trust meter.

1. At first, every request goes to the manager.
2. After 20 reviews, if the estimated share of mistakes is under 10%, small and medium requests of that type get an instant yes.
3. On quiet days the manager goes back over those instant yeses, riskiest types first. A mistake found within 10 days can still be fixed.
4. If a type's record gets worse, it loses its instant yes.

The largest 20% of requests always need the manager and then a director.

## Where it breaks

- **More work.** At 12 requests a day, one manager falls behind for good and the average wait reaches 31 days. Earned trust keeps it at 0.54 days, but it misses 21 mistakes a year, because the manager has fewer quiet days for checking.
- **Types that are equally risky.** Trust helps when some types are safer than others. When I made every type equally risky, earned trust missed 14.5 mistakes a year, and checking later without any trust missed 13.
- **Made-up numbers.** The team size, limits and mistake rates are my own choices. The results compare rules inside this office and don't predict a real one.

## Run it

You need Python 3.12 or newer.

```
pip install -r requirements.txt
python server.py
```

Then open http://localhost:8765.

| File | What it does |
|---|---|
| `model.py`, `agents.py`, `trust.py` | The office, the people in it and the trust meters |
| `compare_rules.py` | Reruns the results above and saves them to `results-rules.csv` |
| `experiments.py`, `confirm.py` | An earlier round that tried 72 mixes of extra people and instant yeses |
| `recording.py`, `server.py`, `web/` | The 3D page, which plays back a year that Mesa has already worked out |

`python -m pytest` runs the 36 tests.

## What I'd add next

An office with several departments, AI workers that have to earn trust the same way, and real approval data in place of my made-up numbers.

## License and credits

[MIT](LICENSE). Simulated with Mesa and drawn with [Three.js](https://threejs.org), which is included in `web/vendor` under [its own MIT license](web/vendor/THREE-LICENSE.txt).
