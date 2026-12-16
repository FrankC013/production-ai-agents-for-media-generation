# Project ideas

Start with a task someone already does. Find out what media they need, what they start from and how they judge the result. Both tracks generate media. You can run your capstone on Nebius Serverless AI, your own GPU hardware, or another provider. See the [capstone tracks and rubric](README.md).

## Standard project ideas

Give your agent one record and check the plan, GPU tool calls and outputs before you run a batch.

- Product ad studio. Use a shop owner's product photo and brief to generate a keyframe and a short video. Check that the product stays recognisable from frame to frame.
- Podcast production assistant. Use a producer's episode notes and approved quotes to generate cover art and a spoken teaser. Check that the teaser's claims match the notes.
- Video localisation. Use a trainer's lesson clip, transcript and target language to generate dubbed audio and a localised video intro. Check names, timing and pronunciation.
- Illustrated storybooks. Use an educator's story brief and target reading level to generate illustrations, narration and a short animated scene. Check that the main character looks consistent across the still and animated scenes.
- Paper-to-explainer video. Turn a paper's key findings into a storyboard, illustrated scenes and a narrated explainer. Check the narration and captions against the paper.

## Ideas discussed in live sessions

| Idea | What you could build | Where it came up |
| --- | --- | --- |
| Course promo or explainer video | Split a brief into scenes, select a model for each scene and assemble the clips. Check that pacing and visual style hold across cuts. | Mikhail Rozhkov, [pre-course Q&A, 24:06](https://www.youtube.com/watch?v=iACtrkiXndw&t=1446s) |
| Short ads for Instagram or TikTok | Turn a product or campaign brief into several platform-specific creatives. Check whether each clip shows the product clearly and meets the brief. | Alexey Grigorev, [pre-course Q&A, 26:22](https://www.youtube.com/watch?v=iACtrkiXndw&t=1582s) and [launch Q&A, 30:05](https://www.youtube.com/watch?v=Y5__PUmOTdg&t=1805s) |
| Batch of 15–20 second videos | Generate short clips from a batch of scripts, with a check for usable results before delivery. A participant described a batch of 40 clips. | Participant question discussed by Alexey and Mikhail, [launch Q&A, 55:33](https://www.youtube.com/watch?v=Y5__PUmOTdg&t=3333s) |
| Animated greetings for children | Turn a toy shop's mailing list into personalised cards with an image, a short video, a spoken greeting or a jingle. For a three-scene cartoon, show the child making a wish, receiving the gift and using it. Keep the character and visual style consistent across scenes. | Mikhail introduced the Santa example in the [workshop, 1:02:53](https://www.youtube.com/watch?v=XzS6MrNfrcA&t=3773s). Alexey and Mikhail expanded it in the [launch Q&A, 1:15:19](https://www.youtube.com/watch?v=Y5__PUmOTdg&t=4519s). |
| Space animation for a child | Start with a child's interest in space and make a short animation of stars with sound. Use the same structure for other interests. | Alexey, [9 December Q&A, 10:51](https://www.youtube.com/watch?v=bhue-n3bkwk&t=651s) |
| Social post visuals and campaign batches | Generate an image for a specific post or make several campaign assets from a batch of briefs. The sunflower image in the demo illustrates how a chat interface could call the generation endpoint and report progress. | Alexey, [9 December Q&A, 10:37](https://www.youtube.com/watch?v=bhue-n3bkwk&t=637s) and [46:25](https://www.youtube.com/watch?v=bhue-n3bkwk&t=2785s) |
| ComfyUI or n8n media workflow | Pick a real media task and use a visual workflow to invoke Nebius Serverless Jobs or Endpoints. Show the inputs, generated assets and how the workflow handles a long-running job. | Mikhail, [launch Q&A, 52:21](https://www.youtube.com/watch?v=Y5__PUmOTdg&t=3141s) and [November office hours, 15:43](https://www.youtube.com/watch?v=Bl5_35gyzRs&t=943s) |
| Synthetic media for robotics | Generate images, clips or simulated scenes for a particular robotics task. Define what makes a sample useful for training or evaluation. | Mikhail discussed this as an industry application, [pre-course Q&A, 25:35](https://www.youtube.com/watch?v=iACtrkiXndw&t=1535s) |

The [Media Factory examples](../examples/mediafactory/README.md) include a coffee ad, a product catalogue and illustrated stories with speech and sampled video. [Homework 1](../cohorts/2026/homework/01-consistent-media-generation-on-serverless-gpus/homework.md) has smaller starting points: a cartoon or comic panel, a gift card, a product shot, a storybook illustration, a social loop, a voice greeting, a podcast intro, a jingle or a background track. You can expand one of these into a capstone or start from your own problem.

## Research project ideas

Take a generation task and test one change against a baseline. Use the same input records for both runs so you can compare the results.

- Compare image models for product ads. Generate keyframes with a smaller and a larger model on the same briefs and hardware. Measure cost and latency per accepted keyframe, and track how often products stay recognisable.
- Generate the same storybook scenes with and without a trained style adapter (LoRA). Ask reviewers how often they recognise the same character across scenes and whether the images match the prompt.
- Check whether reviewing keyframes before animation saves GPU time. Generate clips from the same briefs with and without a keyframe quality check. Compare the cost per accepted clip, the acceptance rate and the number of GPU video jobs.
- **Fit video generation on a smaller GPU.** Run the baseline on Nebius Serverless AI, then compare it with a smaller, quantised or distilled model on the same clips. Record GPU memory, runtime, cost and any quality loss. You can also test whether the optimised model runs on local hardware. Mikhail and Alexey discussed both directions during the [pre-course Q&A, 56:02](https://www.youtube.com/watch?v=iACtrkiXndw&t=3362s) and [launch Q&A, 46:40](https://www.youtube.com/watch?v=Y5__PUmOTdg&t=2800s).
- **Compare serving costs at different volumes.** Use the same briefs at several batch sizes to compare an existing media API with a generation run on Nebius Serverless AI. Measure the cost per accepted result, including setup time, and record any differences in output quality or control. Alexey and Mikhail discussed the cost and customisation trade-offs in the [workshop, 54:57](https://www.youtube.com/watch?v=XzS6MrNfrcA&t=3297s).
- **Test whether a faster GPU costs less per asset.** Run the same model and inputs on two Nebius GPU types. Compare runtime and cost per accepted asset. Mikhail noted that a higher hourly rate can still lead to a lower generation cost in the [launch Q&A, 1:18:14](https://www.youtube.com/watch?v=Y5__PUmOTdg&t=4694s).
- **Test whether selected keyframes preserve continuity.** Create the same sequence with and without keyframes at important moments. Compare motion, identity and whether the events still make sense across the clip. Add a check for objects that are easy to misrender, such as the telescope discussed by Mikhail. [November office hours, 32:54](https://www.youtube.com/watch?v=Bl5_35gyzRs&t=1974s) and [34:08](https://www.youtube.com/watch?v=Bl5_35gyzRs&t=2048s).

For more research directions, look for a generation failure or cost problem in the course examples and talk to someone who deals with it. Mikhail pointed to the lesson examples and Alexey suggested talking to researchers about actual problems in the [November office hours, 59:49](https://www.youtube.com/watch?v=Bl5_35gyzRs&t=3589s).

## Prompts to use with an AI assistant

Find a task to automate.

> Interview me one question at a time about work I know well. Ask who does the task, how often it happens, what inputs I can use and what image, audio or video they need. Then propose three problems. For each, name the audience, give an example input record and describe one output they would use. Mark assumptions I should check with someone who does the work.

Plan a Standard project.

> Help me turn [problem] into a Standard capstone. Suggest two GPU media models I can run on my chosen hardware or provider. Walk through one record from input to saved assets and tell me what the agent would check before accepting them. Identify where to save job state so I can resume a batch, and what I should measure as I scale up. Give me the smallest run I can try first.

Design a Research experiment.

> Help me turn [problem] into a Research capstone that generates media on my chosen hardware or provider. Suggest one hypothesis, a baseline, one change to test and a set of inputs to reuse in both runs. Propose a quality check and a cost or latency measure. Say what results would support the hypothesis and what could make the comparison misleading.

You can use the optional [capstone proposal template](proposal-template.md) to sketch your audience, a sample input and a quality check. You can change your idea as you learn. Bring your idea and any open questions to the [16 December Live Q&A](https://datatalks.club/events/475/production-ai-agents-live-qa-16-december-2026) at 17:00 CET.
