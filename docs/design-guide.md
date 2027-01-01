# Design guide

How to make a code scan is in [scanning.md](scanning.md). This page is about making it worth looking at, with one person directing a group of AI agents.

Three facts to start with:

- **Most points can be chosen freely.** Your data, usually a web address, fills only a small part of a large code. The rest is filler, and we compute it so that the code follows a picture. We call this *solving*.
- **A scanner reads only the middle of each point.** Between the middles, you can draw what you like.
- **Only the three big corner markers have to stay.** Nearly everything else can bend.

## 1. One idea per piece

Say in one sentence what a stranger should see. Then show a rough version, small, to someone who hasn't heard the sentence. Refine only once they get it.

| | **Play with the code** | **Hide the code** |
|---|---|---|
| **People think** | "What happened to that QR code? That can't work." | "Nice picture. Wait, that's a QR code?" |
| **Examples** | it melts, ripples, or gets pulled by a magnet | a crowd, an ocean, a newspaper page |

Both are equally good, and so is anything in between.

- **Each piece has its own rules.** Agents like to turn praise for one piece into a style for all of them. Praise and criticism belong to one piece only.
- **Corner markers** are a ring around a filled centre. They can be round, square or an object with that structure. The three can differ and don't have to pretend to be anything, but they should fit the picture and each other. [Which shapes scan](elements.md#corner-markers-finder-patterns).

## 2. Make it read, don't add to it

When something is hard to recognise, agents make it bigger or add detail. Usually it needs a clearer shape instead.

- **Detail should live in the story, not in the visuals.** It earns its place when it tells something: who is doing what, and why.
- **Let things react to each other**, in whatever way suits the style: they might overlap, push each other aside or cast shadows, for example. Otherwise they can look like stickers.
- **The best detail also does the code's work.** If the code needs a dark spot, find something in the scene that would be dark there.

## 3. A different tool for each part

No single tool makes a whole picture well.

| Tool | Good for | Watch out |
|---|---|---|
| **Code that draws vector shapes** | anything with a rule: lines, particles, scattered objects, animation | looks technical; single points in a row look like beads |
| **Vector shapes drawn by hand** (an agent can too: draw, render, look, correct) | what people look at first, and the last awkward spots | slow; check the lines up close for kinks and gaps |
| **Diffusion model** | atmosphere, water, painterly light | raw pictures don't scan; guided too strongly by the code, they turn into a maze |
| **Painting program** that the agent steers stroke by stroke, such as [MyPaint](https://www.mypaint.app) | texture, fine-tuning with real strokes | round stroke ends look like capsules; strokes that spill into the next point break scans |
| **Small pixel fixes** | the last few weak points | hundreds of them turn the picture into crumbs |

They are strongest together. A route for a painted scene:

1. **Paint** the scene with the diffusion model, without any code.
2. **Solve** the code that fits this painting best.
3. **Draw** shapes that belong in the scene over the points that are still wrong.
4. **Melt it together:** run the result through the model again, lightly, while holding the middle of each point in place. This took one of our pictures from about 700 wrong points to 10.
5. **Fix** the last few points by stroke or pixel.
6. **Add** logo, lettering and corner markers as clean vectors.

## 4. Specialists and reviews

Give parts of the work to separate agents, so that nobody judges their own drawing.

- **Asking for a drawing:** first the whole picture and its idea, then the place, the size, and what the code needs there. Judge the result inside the picture, not on its own.
- **Reviewing, first pass:** the whole picture, small, by an agent that knows nothing about it. What does it see?
- **Reviewing, second pass:** each element alone. Does the shape show what it is meant to be? Are the lines clean? Agents that draw SVGs by hand often leave kinks, wobbly curves and edges that don't quite meet.
- **Then explain the idea.** "It looks like a QR code" is a flaw in one piece and the point of another.
- **Compare with earlier versions.** Every round of fixes can make a picture cleaner and a little duller.
- **Be prepared to iterate with the user.** When depends on how they work: some want to see the first concept, others the first complete version. Pass on their feedback in their own words.
