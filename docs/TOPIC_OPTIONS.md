# Practical AI project topics

## Recommended: QueryLens — an AI analytics assistant

Ask a shop-data question in ordinary English and inspect the generated SQL, result table, and chart. Demonstrate both useful answers and controlled failures.

This is a good fit when you want to combine AI integration with databases, testing, debugging, and engineering judgment. It also has an objective evaluation path: compare actual database results with expected results.

## Alternatives

| Topic | User problem | Convincing demo | Meaningful evaluation | Main difficulty |
| --- | --- | --- | --- | --- |
| University FAQ with sources | Find rules across supplied university documents | Answer a question and open the supporting passage | Answer correctness, evidence support, and refusal when the documents are silent | Retrieval and document extraction errors can look like model mistakes |
| Incident log investigator | Understand a small service failure from logs | Reconstruct a timeline and cite the lines supporting a hypothesis | Correct incident category and evidence selection on labeled synthetic scenarios | Root-cause claims need credible evidence and uncertainty handling |
| Study quiz coach | Turn lecture notes into useful revision questions | Generate a quiz, grade an answer, and explain a misconception | Human-reviewed question quality and grading against a rubric | Fluent questions and feedback can still be factually wrong |

## Why choose QueryLens for this version?

- The demo has a visible chain from question to SQL to a calculated result.
- A small synthetic dataset makes examples shareable and repeatable.
- Correctness, refusal behavior, and execution restrictions can be tested separately.
- The scope can stay small while still showing joins, aggregation, failure handling, and live model integration.

The trade-off is that SQL correctness depends on precise business definitions. A wrong denominator or missing status filter can produce a credible-looking chart with the wrong answer.

If the course requires training a model yourself, confirm that requirement before proceeding. The current QueryLens live mode integrates a pretrained model. A separately evaluated intent classifier or a different supervised-learning topic would be a better starting point for a mandatory training requirement.
