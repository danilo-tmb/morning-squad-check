# Update 2 video script (narration)

## 1. title
Morning Squad Check. Update two: evaluation and agentic workflow.

## 2. problem
Quick recap. Every morning, a soccer performance staff has to decide which of twenty-seven players needs a closer look. My tool compares each player to her own last twenty-eight days, and it flags when the data is too thin to say anything. The rule is simple: code computes, the A I explains, and staff decide. It does not predict injuries.

## 3. workflow
Here is the workflow. First, code tools read the wellness and training-load data, check data quality, and compare each player to her personal baseline. Code sets the status: Routine, Look closer, or Needs more info, and puts at most five players at the top of the list. Then a retrieval step pulls approved sources, so far the SoccerMon dataset paper. The language model gets this verified packet. It decides which findings to explain, whether to cite the source, and how to say it, and it must hold back when data is missing. It does not call tools or change the status. That limit is on purpose, so every number can be traced. Next, an automatic check rejects any brief with new numbers, medical or cause-and-effect language, or a missing abstention. A rejected brief is never shown. Finally, staff make the decision.

## 4. app
This is what staff see. A squad view with the status of every player, and for each flagged player, the comparison with her baseline and a short A I brief that passed the check.

## 5. evaldesign
For the evaluation, I froze six held-out dates before running anything. From these I sampled twenty-two cases: every Look closer case, plus two Needs more info cases per date. I compared my system with a simple baseline: the same model, Claude Opus five point five, given the raw data and a plain question, with no tools and no rules. I measured invented numbers, banned language, holding back on missing data, and the pass rate of the check. I also graded every answer myself, with the versions hidden, and timed the morning review by hand and with the app.

## 6. results_a
First, the triage itself. Out of one hundred sixty-two player-days, ten were Look closer, forty were Routine, and one hundred twelve, about seventy percent, were Needs more info. So the biggest problem in this data is missing information, not worrying scores. The safety rules held: never more than five priority players a day, and no player missing today's answers marked Routine.

## 7. results_b
Now the A I answers. My system never used a number that was not in its input. The plain prompt did, in four of twenty-two. The plain prompt also used injury, medical or training-advice words in fifteen of twenty-two answers. Both versions held back on all twelve missing-data cases. But here is the surprise: my own check rejected eighteen of my system's twenty-two briefs.

## 8. changed
So I looked at why. None of the rejections were about safety. They were about wording: staff may review, zero recorded load, because of missing data. The check blocks those words on purpose. I did not loosen the check. I fixed the prompt, telling the model which wording gets rejected and what to write instead. On the same twenty-two cases, the pass rate went from four to twenty. The last two failed on the word questionnaire. I left them, to avoid tuning more on the same cases.

## 9. human
In my blind grading, both versions were true to the data. The plain prompt was rated more useful on Look closer cases, because it adds context like recent load and missing days. That is my next change: code should add that context, so the model can explain it safely. On timing, I reached a morning short list in about twenty-three seconds with the app, versus fifty-six by hand, and the app time already includes the reason for each flag. By hand, I picked mostly different players, which shows why comparing each player to her own baseline matters, but there is no ground truth here.

## 10. compare
Compared with Update one: then I had a working prototype, briefs written by hand with ChatGPT on demo dates, and an evaluation plan. Now I have results on held-out dates, a baseline comparison, and a prompt change driven by those results. Next: richer context from code, shorter Needs more info briefs, and a log of staff decisions.

## 11. limits
Limits: one reviewer who built the system, grading only partly blind, twenty-two cases from six dates, and no real staff yet. All results are descriptive. This video was produced with Claude from my project files and results. I am happy to take your questions.