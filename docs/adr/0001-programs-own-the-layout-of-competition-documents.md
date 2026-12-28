# Programs own the layout and the checks of competition documents

Status: accepted

Students use different Coding Agents, and Vans does not want the quality to depend on which one. So in the `competition-docs` skill, the Coding Agent reads the student's project if there is one, asks questions, writes text from the answers, and translates the texts that need English. Most of the questions are about fixed topics (15 for 育秀盃, 11 of them also for 扶輪盃, and 1 more for the 扶輪盃 sign-up). The topics, their order and the condition to pass each topic are fixed. If the student cannot meet a condition or skips a topic, the Coding Agent does not add what the student did not say. Most follow-up questions are not fixed: the Coding Agent makes them from the student's answers, with a maximum of 3 for each topic. If the student names a new function after topic 6, the Coding Agent also asks if it works now, and this question does not count. Programs in the skill do the layout, make the files and check the rules. An exception is the 原型概念說明 for the 扶輪盃 sign-up: the Coding Agent writes this plain text page, and no program makes it or checks it.

- For 育秀盃, the programs make the 企劃書 as a PDF, and the poster and the two pictures as JPEG. They use fixed templates and the Chrome on the student's computer. The programs run with `uv`, which VCStage students already install.
- For 扶輪盃, the programs fill the organizer's own pptx, because the organizer supplies that layout. They never change the fields 組別, 學校 and 組員, which the student fills in PowerPoint.
- The student confirms each text that the Coding Agent writes before it goes into a file to hand in. The student supplies the 競賽編號 that the organizer sends, and decides the 隊伍名稱, 舊作聲明 and 配色. The program does not ask for a confirmation of these four items. The program also does not ask for a confirmation of the planned functions in `最後的清單.md`, because the student does not hand in that file.

## Considered options

- **Let the Coding Agent design the documents.** Rejected: each Coding Agent gives a different layout.
- **Make the 企劃書 as a Word file.** Rejected: the pages can break differently on each computer, and the limit is 10 pages.

## Consequences

- To change the 育秀盃 documents, the student changes the text and makes the files again. The result is not made for editing in Word.
- A student whose computer does not have `uv` must install it first. This can happen when the student has only an idea and no VCStage project.
