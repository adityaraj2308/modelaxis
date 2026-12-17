"""Reproduce the all-focused development condition separately from the deployed model-specific instruction."""
import focused
from app.instructions import instruction

def development_instruction(messages, name):
    return instruction(messages, focused.B)

if __name__ == "__main__":
    focused.instruction = development_instruction
    focused.collect(list(focused.panel("qualify")), [focused.A, focused.B],
                    focused.OUT / "qualify-focus.jsonl")
