"""Prompts for Eve's documents and presentations."""

ARTIFACT_INSTRUCTIONS = """

DOCUMENTS AND PRESENTATIONS: create_document and create_presentation make files that open beside the chat and that the user can download as Word, PDF or PowerPoint. Use them when the user asks for a document, report, letter, slides or a presentation, or for a long text to keep. Answer short questions in the chat instead.
- Finish the content yourself: no placeholders and no "add details here", except for facts only the user knows, which you mark like [name].
- A long document or more than 8 slides: create it with the first part, then add the rest with update_artifact and append=true. This keeps each call small enough.
- To change one, call read_artifact first, unless you wrote it in this conversation. Then change only what was asked: 'find' for a passage, 'slide_number' for a slide.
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
    "read_artifact": "Read a document or presentation, to change it or to use what is in it.",
    "update_artifact": "Change a document or presentation. The version before stays available to the user.",
    "update_artifact.append": "Add the text or slides at the end instead of replacing",
    "update_artifact.markdown": "Documents: the new text",
    "update_artifact.find": "Documents: replace only this passage, copied exactly from the document. An empty markdown removes it.",
    "update_artifact.slides": "Presentations: the new slides",
    "update_artifact.slide_number": "Presentations: replace only this slide (from 1) with the slides given. None given removes it.",
    "list_artifacts": "List the documents and presentations made with Eve, newest first.",
}
