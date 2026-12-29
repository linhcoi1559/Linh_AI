# Adaptable presentation layout recipes

These recipes demonstrate the included example, not a mandatory sequence or a slide-count limit. Build exactly the user-requested number of pages by selecting, reordering, adapting, adding or removing recipes. Preserve the visual language without forcing every example composition into the output. Set each folio from its actual page position and total; use `data-page-number` for the shared paging engine.

Use each image slot only once. Preserve the accompanying theme, page-specific hierarchy and composition. Text and diagrams stay editable.

## 1. Small teams learn fast

```html
<section class="slide s1 " data-slide-id="opening"><div class="canvas"><div class="small intro">A useful experiment begins with a question the team cannot answer yet. Make the first test small enough to try, clear enough to discuss, and honest enough to change your mind.</div><div class="title"><h1><span class="yellow">SMALL TEAMS</span><br>LEARN FAST</h1></div><div class="art"><div data-art-slot="01" role="img" aria-label="Original thoughtful inventor with a yellow idea bulb and tiny rocket"></div></div><div class="star a"><svg viewBox="0 0 100 100"><path d="M43 3h14v31l22-22 10 10-22 22h30v14H67l22 22-10 10-22-22v30H43V68L21 90 11 80l22-22H3V44h30L11 22l10-10 22 22Z"/></svg></div><div class="star yellow b"><svg viewBox="0 0 100 100"><path d="M43 3h14v31l22-22 10 10-22 22h30v14H67l22 22-10 10-22-22v30H43V68L21 90 11 80l22-22H3V44h30L11 22l10-10 22 22Z"/></svg></div><div class="footer">Fieldwork Notes<br>A practical team guide</div><div class="footer right">One question.<br>One useful next step.</div></div></section>
```

## 2. Find the question before the plan

```html
<section class="slide s2 " data-slide-id="question"><div class="canvas"><div class="art"><div data-art-slot="02" role="img" aria-label="Original three-person team around an idea bulb"></div></div><div class="copy"><h2>FIND THE<br>QUESTION<br><span class="yellow">BEFORE THE<br>BIG PLAN</span></h2><p>Write down what must be true for the idea to work. Choose the assumption that matters most and that the team understands least. Describe the situation, the people involved and the behavior you want to understand. Avoid packing several unrelated uncertainties into one test.</p><p>A question gives the first test a purpose. It also makes the result easier to interpret. For example, ask where someone gets stuck in a task before deciding which feature to build. Keep the question visible while the team designs the activity.</p></div><div class="star a"><svg viewBox="0 0 100 100"><path d="M43 3h14v31l22-22 10 10-22 22h30v14H67l22 22-10 10-22-22v30H43V68L21 90 11 80l22-22H3V44h30L11 22l10-10 22 22Z"/></svg></div><div class="star yellow b"><svg viewBox="0 0 100 100"><path d="M43 3h14v31l22-22 10 10-22 22h30v14H67l22 22-10 10-22-22v30H43V68L21 90 11 80l22-22H3V44h30L11 22l10-10 22 22Z"/></svg></div></div></section>
```

## 3. Build a small enough first step

```html
<section class="slide s3 " data-slide-id="foundation"><div class="canvas"><div class="small a">A first test is a learning tool. Its scope should fit the question, the time available and the decision it can inform.</div><div class="small b">Agree on what the team will observe before beginning. Keep the plan simple enough that another person can explain it.</div><div class="copy"><h2>BUILD A<br>SMALL ENOUGH<br><span class="yellow">FIRST STEP</span></h2><p>Make one thing tangible. A sketch, conversation or rough model can help reveal what a longer plan might miss. Define a clear stopping point, and agree on who will record the observations. The first version only needs enough detail to make the question testable.</p></div><div class="art"><div data-art-slot="03" role="img" aria-label="Original teammates testing a paper bridge"></div></div><div class="star a"><svg viewBox="0 0 100 100"><path d="M43 3h14v31l22-22 10 10-22 22h30v14H67l22 22-10 10-22-22v30H43V68L21 90 11 80l22-22H3V44h30L11 22l10-10 22 22Z"/></svg></div><div class="star yellow b"><svg viewBox="0 0 100 100"><path d="M43 3h14v31l22-22 10 10-22 22h30v14H67l22 22-10 10-22-22v30H43V68L21 90 11 80l22-22H3V44h30L11 22l10-10 22 22Z"/></svg></div></div></section>
```

## 4. Look for useful signals

```html
<section class="slide s4 " data-slide-id="signals"><div class="canvas"><div class="small a">A result becomes more useful when the team knows what it was looking for and what the test could not show.</div><div class="copy"><h2>LOOK FOR<br>USEFUL<br><span class="yellow">SIGNALS,<br>NOT APPLAUSE</span></h2></div><div class="art"><div data-art-slot="04" role="img" aria-label="Original teammates around a launch experiment"></div></div><div class="small b"><p>Notice what people do, where they hesitate and what they ask without prompting. Keep the observation separate from your interpretation. Record a concrete action or phrase before writing down what you think it means. This gives the team something specific to revisit together.</p><p>Encouraging comments can start a conversation. They do not, by themselves, answer every question about an idea. Look for the difference between liking a concept and being able to use it. When the evidence is ambiguous, describe the uncertainty instead of forcing a conclusion.</p></div><div class="star a"><svg viewBox="0 0 100 100"><path d="M43 3h14v31l22-22 10 10-22 22h30v14H67l22 22-10 10-22-22v30H43V68L21 90 11 80l22-22H3V44h30L11 22l10-10 22 22Z"/></svg></div><div class="star yellow b"><svg viewBox="0 0 100 100"><path d="M43 3h14v31l22-22 10 10-22 22h30v14H67l22 22-10 10-22-22v30H43V68L21 90 11 80l22-22H3V44h30L11 22l10-10 22 22Z"/></svg></div></div></section>
```

## 5. Use tools to shorten the loop

```html
<section class="slide s5 " data-slide-id="tools"><div class="canvas"><div class="copy"><h2>USE TOOLS TO<br><span class="yellow">SHORTEN THE<br>LEARNING LOOP</span></h2></div><div class="small a">Pick the simplest tool that makes the question easier to explore. Add complexity only when the test needs it.</div><div class="small b"><p>A shared sketch can expose different assumptions. A small prototype can make an interaction visible. A clear record can help the team compare what happened.</p><p>The useful output is a better-informed decision. Before adding another tool, ask what it will help the team notice or explain. A more elaborate setup is only worthwhile when it improves the quality of the learning.</p></div><div class="art"><div data-art-slot="05" role="img" aria-label="Original cloud and network learning scene with two adults"></div></div><div class="star a"><svg viewBox="0 0 100 100"><path d="M43 3h14v31l22-22 10 10-22 22h30v14H67l22 22-10 10-22-22v30H43V68L21 90 11 80l22-22H3V44h30L11 22l10-10 22 22Z"/></svg></div><div class="star yellow b"><svg viewBox="0 0 100 100"><path d="M43 3h14v31l22-22 10 10-22 22h30v14H67l22 22-10 10-22-22v30H43V68L21 90 11 80l22-22H3V44h30L11 22l10-10 22 22Z"/></svg></div></div></section>
```

## 6. Make learning a team habit

```html
<section class="slide s6 " data-slide-id="team"><div class="canvas"><div class="copy"><h2>MAKE LEARNING<br>A SHARED<br><span class="yellow">TEAM HABIT</span></h2></div><div class="small"><p>Give each person a clear part in the experiment: ask, observe, make or record. Leave room for different interpretations.</p><p>End with a short conversation about what changed and what the team needs to understand next. Invite the observer and the maker to compare their notes. Write down the disagreement as clearly as the shared conclusion, then choose one next action together.</p></div><div class="art"><div data-art-slot="06" role="img" aria-label="Original person climbing outlined steps beside a yellow arrow"></div></div><div class="star a"><svg viewBox="0 0 100 100"><path d="M43 3h14v31l22-22 10 10-22 22h30v14H67l22 22-10 10-22-22v30H43V68L21 90 11 80l22-22H3V44h30L11 22l10-10 22 22Z"/></svg></div><div class="star yellow b"><svg viewBox="0 0 100 100"><path d="M43 3h14v31l22-22 10 10-22 22h30v14H67l22 22-10 10-22-22v30H43V68L21 90 11 80l22-22H3V44h30L11 22l10-10 22 22Z"/></svg></div></div></section>
```

## 7. Invite feedback that changes the work

```html
<section class="slide s7 " data-slide-id="feedback"><div class="canvas"><div class="copy"><h2>INVITE FEEDBACK<br>THAT CHANGES<br><span class="yellow">THE WORK</span></h2></div><div class="art"><div data-art-slot="07" role="img" aria-label="Original woman comparing two abstract feedback cards"></div></div><div class="small a"><p>Ask about a recent experience, a concrete difficulty or the way someone would approach the task. Let the person finish before explaining your idea.</p><p>Keep useful surprises visible, especially when they challenge the plan. Ask for an example when a comment is broad. A specific story about a recent experience often gives the team more to work with than a general opinion about a future idea.</p></div><div class="small b">A good follow-up question helps clarify what happened. It does not steer the person toward the answer the team wants.</div><div class="star a"><svg viewBox="0 0 100 100"><path d="M43 3h14v31l22-22 10 10-22 22h30v14H67l22 22-10 10-22-22v30H43V68L21 90 11 80l22-22H3V44h30L11 22l10-10 22 22Z"/></svg></div><div class="star yellow b"><svg viewBox="0 0 100 100"><path d="M43 3h14v31l22-22 10 10-22 22h30v14H67l22 22-10 10-22-22v30H43V68L21 90 11 80l22-22H3V44h30L11 22l10-10 22 22Z"/></svg></div></div></section>
```

## 8. Learn from the unexpected

```html
<section class="slide s8 " data-slide-id="reflection"><div class="canvas"><div class="small a">An unexpected result is a reason to inspect the test and the assumption. It is not automatically proof that the whole idea is wrong.</div><div class="small b">Ask what was observed, what may have influenced it and which part of the question remains unresolved.</div><div class="copy"><h2>LEARN FROM<br><span class="yellow">THE UNEXPECTED</span></h2><p>Keep the useful evidence. Revise the explanation. Choose a next step that reflects what the team now understands. Separate a weak assumption from a poorly designed test, and note which part you would change before trying again.</p></div><div class="art"><div data-art-slot="08" role="img" aria-label="Original two-person reflection scene at a winding-path whiteboard"></div></div><div class="star a"><svg viewBox="0 0 100 100"><path d="M43 3h14v31l22-22 10 10-22 22h30v14H67l22 22-10 10-22-22v30H43V68L21 90 11 80l22-22H3V44h30L11 22l10-10 22 22Z"/></svg></div><div class="star yellow b"><svg viewBox="0 0 100 100"><path d="M43 3h14v31l22-22 10 10-22 22h30v14H67l22 22-10 10-22-22v30H43V68L21 90 11 80l22-22H3V44h30L11 22l10-10 22 22Z"/></svg></div></div></section>
```

## 9. Keep the decision connected to the question

```html
<section class="slide s9 " data-slide-id="decision"><div class="canvas"><div class="copy"><h2>KEEP THE<br>DECISION<br><span class="yellow">CONNECTED TO<br>THE QUESTION</span></h2></div><div class="art"><div data-art-slot="09" role="img" aria-label="Original kneeling facilitator with a feedback-loop board"></div></div><div class="small a">Return to the assumption you started with. Describe what the test supports, what it challenges and what it cannot resolve.</div><div class="small b"><p>The next step may be to continue, change the approach or stop. Make the reason visible so another teammate can understand it.</p><p>A useful decision is proportionate to the evidence available. Record the reason, the remaining uncertainty and the person responsible for the next step. Revisit the decision when new information changes the picture.</p></div><div class="star a"><svg viewBox="0 0 100 100"><path d="M43 3h14v31l22-22 10 10-22 22h30v14H67l22 22-10 10-22-22v30H43V68L21 90 11 80l22-22H3V44h30L11 22l10-10 22 22Z"/></svg></div><div class="star yellow b"><svg viewBox="0 0 100 100"><path d="M43 3h14v31l22-22 10 10-22 22h30v14H67l22 22-10 10-22-22v30H43V68L21 90 11 80l22-22H3V44h30L11 22l10-10 22 22Z"/></svg></div></div></section>
```

## 10. Make one test concrete

```html
<section class="slide s10 " data-slide-id="experiment"><div class="canvas"><div class="copy"><h2>MAKE ONE<br><span class="yellow">TEST CONCRETE</span></h2></div><div class="art"><div data-art-slot="10" role="img" aria-label="Original two-person paper-bridge experiment"></div></div><div class="steps"><div class="step"><b>01</b><span>State the question in one sentence.</span></div><div class="step"><b>02</b><span>Choose a small action that can reveal something.</span></div><div class="step"><b>03</b><span>Record what happened before interpreting it.</span></div></div><div class="star yellow"><svg viewBox="0 0 100 100"><path d="M43 3h14v31l22-22 10 10-22 22h30v14H67l22 22-10 10-22-22v30H43V68L21 90 11 80l22-22H3V44h30L11 22l10-10 22 22Z"/></svg></div></div></section>
```

## 11. Compare the useful differences

```html
<section class="slide s11 " data-slide-id="compare"><div class="canvas"><div class="copy"><h2>COMPARE THE<br><span class="yellow">USEFUL DIFFERENCES</span></h2></div><div class="small">Change one meaningful part of the test when possible, and keep a record of what changed.</div><div class="art"><div data-art-slot="11" role="img" aria-label="Original person examining three small test objects"></div></div><div class="callout">A comparison is easier to discuss when the team can explain how the conditions differ.</div><div class="star a"><svg viewBox="0 0 100 100"><path d="M43 3h14v31l22-22 10 10-22 22h30v14H67l22 22-10 10-22-22v30H43V68L21 90 11 80l22-22H3V44h30L11 22l10-10 22 22Z"/></svg></div><div class="star yellow b"><svg viewBox="0 0 100 100"><path d="M43 3h14v31l22-22 10 10-22 22h30v14H67l22 22-10 10-22-22v30H43V68L21 90 11 80l22-22H3V44h30L11 22l10-10 22 22Z"/></svg></div></div></section>
```

## 12. Start small. Learn clearly.

```html
<section class="slide s12 " data-slide-id="closing"><div class="canvas"><div class="copy"><h1>START SMALL.<br><span class="yellow">LEARN CLEARLY.</span></h1></div><div class="art"><div data-art-slot="12" role="img" aria-label="Original team celebrating a small shared experiment"></div></div><div class="small">Choose one question worth answering.<br><br>Give the next step a clear purpose.</div><div class="aside">Make room for what the result can teach you.</div><div class="star a"><svg viewBox="0 0 100 100"><path d="M43 3h14v31l22-22 10 10-22 22h30v14H67l22 22-10 10-22-22v30H43V68L21 90 11 80l22-22H3V44h30L11 22l10-10 22 22Z"/></svg></div><div class="star yellow b"><svg viewBox="0 0 100 100"><path d="M43 3h14v31l22-22 10 10-22 22h30v14H67l22 22-10 10-22-22v30H43V68L21 90 11 80l22-22H3V44h30L11 22l10-10 22 22Z"/></svg></div><div class="footer">Fieldwork Notes / A practical team guide</div></div></section>
```