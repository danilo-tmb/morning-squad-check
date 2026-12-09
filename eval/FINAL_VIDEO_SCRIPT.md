# Final presentation video script (draft 1, Nov 30)

Target: about 10 minutes (about 1,350 words of narration at the Update 2 voice speed).
Covers the 5 required parts: problem, solution, evaluation, lessons learned, recommendations.
Numbers are spelled out for the voice. [Brackets] = what is on screen.

---

## Part 1 - Problem (about 1:30)

### 1. title
[Title card: Morning Squad Check - final presentation]
Morning Squad Check. A decision-support tool for soccer performance staff. Final presentation.

### 2. problem
[Morning routine: 27 player cards, a clock]
Every morning, the performance staff of a soccer team has to answer one question before training: which players need a closer look today? With twenty-seven players, that means reading wellness answers, sleep, fatigue, readiness, and training load, for every player, every day. It takes time, it depends on who is looking, and it is easy to miss a player whose numbers are normal for the team but unusual for her.

### 3. cost
[Two problems side by side: "unusual for her" / "missing data"]
There are two hidden costs. First, a team-wide view hides personal changes: a readiness of five is fine for one player and a big drop for another. Second, missing data. Players skip their check-ins, and an empty row looks the same as a quiet one. Staff can end up treating "no answer" as "no problem".

### 4. data
[SoccerMon paper card + data table]
I used SoccerMon, a public dataset from a Norwegian women's team: twenty-seven players, daily self-reported wellness and session training load, from twenty twenty to twenty twenty-one. It is real data, and it is messy, which turned out to be the most important finding of the project.

## Part 2 - Solution (about 2:30)

### 5. principle
[Three blocks: Code computes / AI explains / Staff decide]
The design rule is simple. Code computes. The A I explains. Staff decide. The tool does not predict injuries and does not give medical or training advice. It sorts the squad and explains why.

### 6. workflow
[Workflow diagram, step by step]
Here is the workflow. Code tools read each player's data, check data quality, and compare today with her own last twenty-eight days. Code sets one of three statuses: Routine, Look closer, or Needs more info when there is not enough data to judge. At most five players go to the top of the list. Then code builds a verified packet: the comparisons, the data-quality checks, a short summary of the last seven days, and one approved source, the SoccerMon paper, retrieved for context. The language model reads only this packet. It decides what to explain, whether to cite the source, and when to hold back. It cannot change a status or add a number. An automatic check then rejects any brief with a number not in the packet, medical or cause-and-effect wording, or a missing abstention. A rejected brief is never shown.

### 7. app
[App screenshots: squad view, player detail, AI brief]
This is what staff see. The squad view shows every player's status, with priority players first. For a flagged player, the charts compare each day with her baseline, and the A I brief explains the finding in plain words. For example: readiness four against her usual six point seven five, sleep and fatigue also below her usual, and this week's load above a typical week.

### 8. human
[App: Staff decision panel + decision log]
The last step is always a person. Staff record a decision for each player: agree, override, or need more info. An override needs a short reason. Every decision is saved to a log, and earlier entries are kept, so the team can see later what was decided and why. The system suggests. Staff decide.

## Part 3 - Evaluation (about 3:00)

### 9. evaldesign
[Evaluation design card: held-out dates, two arms, metrics]
I wrote the evaluation plan before running anything. I tested on held-out dates and compared my system with a simple baseline: the same model, Claude Opus five point five, given the raw data table and a plain question, with no tools and no rules. I measured four things automatically: numbers not in the input, banned medical or advice wording, holding back when data is missing, and the pass rate of the check. Then I graded answers by hand, blind to which version wrote them, and timed the morning review with and without the app.

### 10. triage
[Status counts bar: Routine / Look closer / Needs more info]
First, the triage. On the final six held-out dates, one hundred sixty-two player-days: thirteen Look closer, forty-four Routine, and one hundred five, about two thirds, Needs more info. The safety rules held: never more than five priority players a day.

### 11. runs
[Pass rate: 4 -> 20 -> 22 of 22]
The A I answers went through three rounds. In round one, my own check rejected eighteen of twenty-two briefs. None were unsafe. They failed on wording like "staff may review" or "zero load". I fixed the prompt, not the check, and the pass rate went to twenty of twenty-two. For the final round, I added code-computed recent context and tested on six new dates never used for tuning. All twenty-two briefs passed.

### 12. compare
[Side by side table: System vs Plain prompt]
Against the plain prompt, on the new dates: my system used no number that was not in its input. The plain prompt did in four of twenty-two answers. The plain prompt used injury, medical or training-advice words in thirteen of twenty-two answers, my system in none. My system held back on all twelve missing-data cases. And it was shorter: fifty-five words on average, against eighty-nine.

### 13. usefulness
[Usefulness scores: 2.17 vs 2.33, 1.5 vs 2.0]
But safe is not the same as useful. In my blind grading, both versions were true to the data. The plain prompt was still rated a bit more useful: two point three versus two point two on Look closer cases, and two versus one point five on missing-data cases. The added context helped only a little.

### 14. timing
[Timing: 56 s by hand vs 23 s with the app]
On time: by hand, I needed about fifty-six seconds to pick a short list from the raw data. With the app, about twenty-three seconds, and the app already shows the reason for each flag.

## Part 4 - Lessons learned (about 1:30)

### 15. lessons
[Three lesson cards]
Three lessons. One: the biggest problem was not worrying scores, it was missing data. Two thirds of player-days could not be judged, and saying that clearly is a result, not a failure. Two: a strict safety check has a price. My first version was safe but almost never shown. Evaluation found that, and the fix was in the prompt, not in loosening the rules. Three: staff want more than safe facts. My grading notes kept asking for the brief to connect things, like more tired after a load increase. The tool deliberately does not guess causes. That trade-off between safety and usefulness is the real design question.

## Part 5 - Recommendations (about 1:00)

### 16. recommendations
[Recommendation list]
My recommendations. First, fix the data before the A I: a daily check-in reminder would turn many Needs more info cases into real answers. Second, add more context computed by code, not guessed by the model: which metrics did not change, very low values, and load changes next to wellness changes. Third, test with real staff, not just me, and use the decision log to see where they agree or override. Only then consider any automation.

### 17. limits
[Limits card]
Limits: one reviewer who built the system, partly blind grading, twenty-two cases per round, one model, and no real staff yet. All results are descriptive. This video was produced with Claude from my project files and results. Thank you, I am happy to take your questions.
