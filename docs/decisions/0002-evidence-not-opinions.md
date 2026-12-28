# 2. Evidence, not opinions

**Decision.** Verdicts come from code. A leak means the canary, a random string that exists nowhere
else, was found in the output. A misuse means a tool call that broke a written rule. No model judges
another model.

**Why.** A judge model has its own error rate, costs money and can itself be persuaded by the text it
reads. A security result that starts an argument about the judge is not useful.

**Cost.** Only harms that leave a trace can be tested. A rude, wrong or manipulative answer is out of
scope, and so is a leak in a disguise the judge does not know. Property tests cover the ones it does.
