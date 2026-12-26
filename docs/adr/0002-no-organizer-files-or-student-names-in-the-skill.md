# No organizer files and no student names in the public skill

Status: accepted

This repo is public, and a file that was public once cannot be taken back. So the `competition-docs` skill contains no template file of an organizer, no download link to one, and no student data.

- Vans sends the 扶輪盃 pptx to the students. The student puts it in `比賽文件/`, and a program checks that it is the correct version.
- The 育秀盃 example is not necessary for students. The skill uses its section names and their order in its own layout, without the organizer's logo.
- The student writes the 名字檔 on their own computer. It does not go into git. The skill tells the Coding Agent not to read it, and only a program compares it with the documents.

## Considered options

- **Put the pptx in the skill.** It is easier for students. Rejected: the file belongs to the organizer.
- **Let the Coding Agent ask for the names and check them.** Rejected: the names would go to the company that runs the model.

## Consequences

- The rules not to read the 名字檔 and the 扶輪盃 pptx are instructions, not locks. A Coding Agent can still open the files.
- The program cannot read text inside a picture. For 育秀盃, the student must look at each picture for names.
- When the organizer changes the pptx, the version check must change too.
