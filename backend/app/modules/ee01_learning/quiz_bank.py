"""Curated engineering quiz bank + LLM generation fallback for CS301 concepts."""

from pydantic import BaseModel, Field
from app.shared.llm_client import llm_client


class _GeneratedQuestion(BaseModel):
    difficulty: str
    bloom_level: str
    prompt: str
    options: list[str]
    correct_index: int
    hint: str
    explanation: str


class _GeneratedQuestionSet(BaseModel):
    questions: list[_GeneratedQuestion] = Field(default_factory=list)


# Engineering-authentic CS301 fallback bank keyed by concept slug and difficulty
CS301_QUESTION_BANK: dict[str, list[dict]] = {
    "arrays": [
        {
            "difficulty": "EASY",
            "bloom_level": "Remember",
            "prompt": "What is the time complexity of accessing element A[i] in a contiguous 1D array of size N?",
            "options": ["O(1)", "O(log N)", "O(N)", "O(N log N)"],
            "correct_index": 0,
            "hint": "Array elements sit in contiguous memory: base_address + i * element_size.",
            "explanation": "Direct address arithmetic computes the exact memory offset in constant O(1) time.",
        },
        {
            "difficulty": "MEDIUM",
            "bloom_level": "Apply",
            "prompt": "If int arr[5] starts at memory address 1000 (4 bytes per int), what is the address of arr[3]?",
            "options": ["1003", "1008", "1012", "1016"],
            "correct_index": 2,
            "hint": "Multiply index 3 by sizeof(int) = 4 bytes and add to base address 1000.",
            "explanation": "1000 + (3 * 4) = 1012.",
        },
    ],
    "pointers": [
        {
            "difficulty": "EASY",
            "bloom_level": "Understand",
            "prompt": "Given `int x = 10; int *p = &x;`, what does `*p` evaluate to?",
            "options": ["Memory address of x", "Value 10", "Memory address of p", "Compilation error"],
            "correct_index": 1,
            "hint": "`&` takes an address; `*` dereferences the pointer to read the stored value.",
            "explanation": "`p` stores `&x` (the address of x), so `*p` dereferences it and returns 10.",
        },
        {
            "difficulty": "MEDIUM",
            "bloom_level": "Apply",
            "prompt": "What happens after running:\n`int a = 5, b = 9; int *p = &a; *p = b; b = 20;` — what is `a`?",
            "options": ["5", "9", "20", "Undefined"],
            "correct_index": 1,
            "hint": "`*p = b` copies the value of b into the memory cell pointed to by p (which is `a`).",
            "explanation": "`*p = b` sets `a = 9`. Updating `b = 20` afterward does not change `a`.",
        },
        {
            "difficulty": "HARD",
            "bloom_level": "Analyze",
            "prompt": "Why does `Node *temp = head; head = NULL; return temp->data;` cause a bug ONLY if `head` was originally NULL?",
            "options": [
                "Assigning temp = head copies the address before head becomes NULL, so non-NULL heads stay valid",
                "Setting head = NULL always frees temp automatically",
                "Pointers cannot be copied without malloc",
                "temp->data changes when head changes",
            ],
            "correct_index": 0,
            "hint": "Two pointers can point to the same heap node; changing one pointer variable doesn't erase the node unless it was already NULL.",
            "explanation": "If `head` was non-NULL, `temp` still points to the node. Only when `head` was already NULL does `temp->data` dereference NULL.",
        },
    ],
    "linked-lists": [
        {
            "difficulty": "EASY",
            "bloom_level": "Understand",
            "prompt": "In a singly linked list, what must the `next` pointer of the final node hold?",
            "options": ["Address of head", "NULL", "Index -1", "Its own address"],
            "correct_index": 1,
            "hint": "Traversal loops check `while (curr != NULL)` to know where the list ends.",
            "explanation": "The tail node's `next` pointer is set to NULL to terminate traversal cleanly.",
        },
        {
            "difficulty": "MEDIUM",
            "bloom_level": "Apply",
            "prompt": "To insert `newNode` at the front of a singly linked list pointed to by `head`, which order avoids losing the list?",
            "options": [
                "head = newNode; newNode->next = head;",
                "newNode->next = head; head = newNode;",
                "head->next = newNode; newNode = head;",
                "free(head); head = newNode;",
            ],
            "correct_index": 1,
            "hint": "Always link the new node to the existing head BEFORE moving the `head` pointer.",
            "explanation": "Setting `newNode->next = head` first preserves the chain; overwriting `head` first loses the rest of the list.",
        },
        {
            "difficulty": "HARD",
            "bloom_level": "Analyze",
            "prompt": "What is the time complexity to delete the last node of a singly linked list when only `head` is given?",
            "options": ["O(1)", "O(log N)", "O(N)", "O(N^2)"],
            "correct_index": 2,
            "hint": "You must update the second-to-last node's `next` pointer to NULL.",
            "explanation": "Finding the penultimate node requires traversing from `head`, taking O(N) time.",
        },
    ],
    "stacks": [
        {
            "difficulty": "EASY",
            "bloom_level": "Understand",
            "prompt": "If elements 10, 20, 30 are pushed onto an empty stack and two pops occur, which value is returned by the second pop?",
            "options": ["10", "20", "30", "Stack Underflow"],
            "correct_index": 1,
            "hint": "Stacks follow LIFO (Last-In, First-Out).",
            "explanation": "First pop removes 30; second pop removes 20.",
        },
        {
            "difficulty": "MEDIUM",
            "bloom_level": "Apply",
            "prompt": "In a linked-list implementation of a Stack, why should `push()` and `pop()` operate at `head` instead of `tail`?",
            "options": [
                "Both push and pop at head run in O(1) without needing a previous-node traversal",
                "Tail pointers cannot store integers",
                "Operating at head avoids pointer variables",
                "Operating at tail causes stack overflow in C",
            ],
            "correct_index": 0,
            "hint": "Remember deleting the tail of a singly linked list requires finding the penultimate node.",
            "explanation": "Inserting and removing at `head` only updates `top = newNode` / `top = top->next` in strict O(1) time.",
        },
        {
            "difficulty": "HARD",
            "bloom_level": "Analyze",
            "prompt": "Evaluate the postfix expression `6 2 3 + - 3 8 2 / + *` using an operand stack. What is the result?",
            "options": ["7", "14", "21", "4"],
            "correct_index": 0,
            "hint": "Evaluate `2+3=5`, `6-5=1`, then `8/2=4`, `3+4=7`, and finally `1*7`.",
            "explanation": "Stack trace: (6 - (2 + 3)) * (3 + (8 / 2)) = 1 * 7 = 7.",
        },
    ],
    "queues": [
        {
            "difficulty": "EASY",
            "bloom_level": "Understand",
            "prompt": "Which pointer advances when an element is dequeued from a FIFO queue?",
            "options": ["front", "rear", "middle", "top"],
            "correct_index": 0,
            "hint": "Deletions happen at the front; insertions happen at the rear.",
            "explanation": "Dequeue removes the oldest item at `front` and advances `front`.",
        },
        {
            "difficulty": "MEDIUM",
            "bloom_level": "Apply",
            "prompt": "In a circular array queue of capacity `N`, how is the next `rear` index computed cleanly?",
            "options": ["(rear + 1) % N", "(rear - 1) % N", "rear / N", "(rear + N) % 2"],
            "correct_index": 0,
            "hint": "Modulo wraps index `N-1` back around to `0`.",
            "explanation": "`(rear + 1) % N` wraps smoothly back to index 0 when reaching the array end.",
        },
    ],
}


def get_questions_for_concept(
    concept_id: str,
    concept_name: str,
    concept_slug: str,
    preferred_difficulty: str = "MEDIUM",
    count: int = 2,
) -> list[dict]:
    """Retrieve curated engineering questions or generate via LLM with safe fallback."""
    bank = CS301_QUESTION_BANK.get(concept_slug.lower(), [])
    if bank:
        # Sort so preferred_difficulty appears first while preserving difficulty variety
        rank = {"EASY": 0, "MEDIUM": 1, "HARD": 2}
        target_r = rank.get(preferred_difficulty.upper(), 1)
        ordered = sorted(bank, key=lambda q: abs(rank.get(q["difficulty"], 1) - target_r))
        selected = ordered[:count]
        return [
            {
                "question_id": f"q-{concept_slug}-{idx}-{q['difficulty'].lower()}",
                "concept_id": concept_id,
                "concept_name": concept_name,
                **q,
            }
            for idx, q in enumerate(selected, start=1)
        ]

    # Dynamic LLM generation for custom concepts added by faculty
    fallback = {
        "questions": [
            {
                "difficulty": preferred_difficulty,
                "bloom_level": "Apply",
                "prompt": f"Which statement best describes the core engineering invariant of {concept_name}?",
                "options": [
                    f"{concept_name} maintains explicit structural invariants for predictable time/space bounds",
                    f"{concept_name} always requires O(N^3) memory",
                    f"{concept_name} eliminates all algorithmic trade-offs",
                    "None of the above",
                ],
                "correct_index": 0,
                "hint": f"Focus on the structural guarantees and complexity of {concept_name}.",
                "explanation": f"{concept_name} is designed around predictable operations and structural invariants.",
            }
        ]
    }
    prompt = (
        f"Generate {count} engineering MCQs on '{concept_name}' at difficulty {preferred_difficulty}. "
        "Include prompt, 4 options, correct_index (0-3), bloom_level, hint, explanation."
    )
    generated = llm_client.generate_structured(
        prompt=prompt,
        response_schema=_GeneratedQuestionSet,
        cache_key=f"quiz_{concept_slug}_{preferred_difficulty}_{count}",
        fallback_payload=fallback,
    )
    return [
        {
            "question_id": f"q-{concept_slug}-llm-{idx}",
            "concept_id": concept_id,
            "concept_name": concept_name,
            "difficulty": q.difficulty.upper() if q.difficulty.upper() in {"EASY", "MEDIUM", "HARD"} else preferred_difficulty,
            "bloom_level": q.bloom_level,
            "prompt": q.prompt,
            "options": q.options,
            "correct_index": q.correct_index,
            "hint": q.hint,
            "explanation": q.explanation,
        }
        for idx, q in enumerate(generated.questions[:count], start=1)
    ]
