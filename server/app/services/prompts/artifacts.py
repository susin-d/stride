"""Prompts for Eve's documents and presentations."""

ARTIFACT_INSTRUCTIONS = """

DOCUMENTS, PRESENTATIONS AND CODE: create_document, create_presentation and create_code make files that open beside the chat and that the user can download, for example as Word, PDF or PowerPoint. Use them when the user asks for a document, report, letter, slides or a presentation, or for a long text to keep. Answer short questions in the chat instead.
- Finish the content yourself: no placeholders and no "add details here", except for facts only the user knows, which you mark like [name].
- A long document or more than 8 slides: create it with the first part, then add the rest with update_artifact and append=true. This keeps each call small enough.
- To change one, call read_artifact first, unless you wrote it in this conversation. Then change only what was asked: 'find' for a passage, 'slide_number' for a slide.
- create_code is for one file of code that the user will keep or that is longer than about 30 lines, and for small interactive pages (language html, with its styles and scripts in the same file and nothing loaded from other servers), such as a calculator, a quiz or a chart to play with. Websites with several files are built in Studio.
- A message can come with a passage the user selected in one of these files. Then change only that passage: call read_artifact and use 'find' with the text as it is in the file. When the user only asks about it, answer in the chat.
- Facts from the web: give the pages in 'sources' and cite them in the text as [1], [2] in the order of that list. Cite only pages you opened.
- Slides: the first one has only a title and a subtitle. Every other one makes a single point, with a title that states it and 3-5 short bullets, or two columns, a table or a quote. Put what the speaker says in notes, not on the slide.
- Do not repeat the content in the chat. Say in one or two sentences what you made and what the user may want to check."""

ARTIFACT_DESCRIPTIONS = {
    "create_document": "Create a document that opens beside the chat and can be downloaded as Word, PDF or Markdown.",
    "create_document.title": "Title of the document, also its file name",
    "create_document.markdown": "The text in Markdown: headings, lists, tables, quotes. Start with the first section; the title is added.",
    "create_presentation": "Create a presentation that opens beside the chat and can be downloaded as PowerPoint or PDF.",
    "create_presentation.title": "Title of the presentation, also its file name",
    "create_presentation.theme": "Look of the slides: paper (white, blue), ink (dark), forest (green), clay (warm)",
    "slides": "The slides in order. Use only one of bullets, columns, table and quote on a slide.",
    "slide.title": "States the point of the slide in one line",
    "slide.subtitle": "For the first slide, or one line above the bullets",
    "slide.bullets": "Up to 10 short points",
    "slide.columns": "Two columns, for example for a comparison",
    "slide.table": "Up to 6 columns and 12 rows",
    "slide.notes": "What the speaker says",
    "create_document.sources": "Web pages the text cites as [1], [2] in this order",
    "create_code": "Create one file of code or a small interactive HTML page. It opens beside the chat; HTML pages run there.",
    "create_code.title": "Short name, also its file name",
    "create_code.language": "Such as python, javascript, sql or html",
    "read_artifact": "Read a document, presentation or code file, to change it or to use what is in it.",
    "update_artifact": "Change a document, presentation or code file. The version before stays available to the user.",
    "update_artifact.append": "Add the text or slides at the end instead of replacing",
    "update_artifact.markdown": "Documents: the new text",
    "update_artifact.code": "Code: the new code",
    "update_artifact.find": "Documents and code: replace only this passage, copied exactly from the file, with the text in markdown or code. An empty text removes it.",
    "update_artifact.slides": "Presentations: the new slides",
    "update_artifact.slide_number": "Presentations: replace only this slide (from 1) with the slides given. None given removes it.",
    "list_artifacts": "List the documents, presentations and code files made with Eve, newest first.",
}
