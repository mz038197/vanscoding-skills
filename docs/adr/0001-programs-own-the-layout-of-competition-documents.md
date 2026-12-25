# Programs own the layout and the checks of competition documents

Status: accepted

Students use different Coding Agents, and Vans does not want the quality to depend on which one. So in the `competition-docs` skill, the Coding Agent only asks fixed questions, writes text from the answers and translates it into English. Programs in the skill do the layout, make the files and check the rules.

- For 育秀盃, the programs make the 企劃書 as a PDF, and the poster and the two pictures as JPEG. They use fixed templates and the Chrome on the student's computer. The programs run with `uv`, which VCStage students already install.
- For 扶輪盃, the programs fill the organizer's own pptx, because the organizer supplies that layout. They never change the fields 組別, 學校 and 組員, which the student fills in PowerPoint.
- The student confirms each text before it goes into a file.

## Considered options

- **Let the Coding Agent design the documents.** Rejected: each Coding Agent gives a different layout.
- **Make the 企劃書 as a Word file.** Rejected: the pages can break differently on each computer, and the limit is 10 pages.

## Consequences

- To change the 育秀盃 documents, the student changes the text and makes the files again. The result is not made for editing in Word.
- A student whose computer does not have `uv` must install it first. This can happen when the student has only an idea and no VCStage project.
