import copy
import json
import os
from datetime import datetime, date

# ---------------------------------------------------------------
# Settings
# ---------------------------------------------------------------
DATA_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "tasks.json")
PRIORITIES = ["Low", "Medium", "High"]
PRIORITY_RANK = {"High": 1, "Medium": 2, "Low": 3}   # smaller number = more urgent
STATUSES = ["Pending", "In Progress", "Completed"]
DATE_FORMAT = "%Y-%m-%d"
NO_DUE_DATE = "9999-12-31"   # tasks without a due date go to the end when sorting
DUE_SOON_DAYS = 3            # "due soon" means due within this many days


# ---------------------------------------------------------------
# Data structure: STACK (for Undo)
# ---------------------------------------------------------------
class Stack:
    """
    Last In, First Out (LIFO). The last action saved is the first one undone.
    push() adds to the top, pop() removes from the top. Both are O(1).
    """

    def __init__(self, limit=10):
        self.items = []
        self.limit = limit

    def push(self, item):
        self.items.append(item)
        if len(self.items) > self.limit:    # keep only the latest actions
            self.items.pop(0)

    def pop(self):
        if self.is_empty():
            return None
        return self.items.pop()

    def peek(self):
        if self.is_empty():
            return None
        return self.items[-1]

    def is_empty(self):
        return len(self.items) == 0


undo_stack = Stack(limit=10)


def save_for_undo(tasks, action):
    """Call this BEFORE changing the tasks, so the change can be undone."""
    undo_stack.push((action, copy.deepcopy(tasks)))


# ---------------------------------------------------------------
# Algorithm: MERGE SORT (for sorting tasks)
# ---------------------------------------------------------------
def merge_sort(items, key):
    """
    Divide and conquer, O(n log n):
    split the list in half, sort each half, then merge them back in order.
    """
    if len(items) <= 1:
        return items
    middle = len(items) // 2
    left = merge_sort(items[:middle], key)
    right = merge_sort(items[middle:], key)

    merged = []
    i = j = 0
    while i < len(left) and j < len(right):
        if key(left[i]) <= key(right[j]):
            merged.append(left[i])
            i += 1
        else:
            merged.append(right[j])
            j += 1
    merged.extend(left[i:])
    merged.extend(right[j:])
    return merged


def urgency_key(task):
    """Most urgent first: overdue, then higher priority, then earlier due date."""
    return (
        0 if is_overdue(task) else 1,
        PRIORITY_RANK[task["priority"]],
        task["due_date"] or NO_DUE_DATE,
    )


# ---------------------------------------------------------------
# File handling (load and save tasks)
# ---------------------------------------------------------------
def load_tasks():
    """Read the task list from the JSON file. Returns an empty list if none."""
    if not os.path.exists(DATA_FILE):
        return []
    try:
        with open(DATA_FILE, "r", encoding="utf-8") as file:
            return json.load(file)
    except (json.JSONDecodeError, OSError):
        print("Warning: tasks.json could not be read. Starting with an empty list.")
        return []


def save_tasks(tasks):
    """Write the task list to the JSON file."""
    with open(DATA_FILE, "w", encoding="utf-8") as file:
        json.dump(tasks, file, indent=4)


def next_task_id(tasks):
    """Give the next available ID number."""
    if not tasks:
        return 1
    return max(task["id"] for task in tasks) + 1


def find_task(tasks, task_id):
    """Return the task with the given ID, or None if it does not exist."""
    for task in tasks:
        if task["id"] == task_id:
            return task
    return None


# ---------------------------------------------------------------
# Date helpers
# ---------------------------------------------------------------
def now():
    return datetime.now().strftime("%Y-%m-%d %H:%M")


def days_left(task):
    """Days until the due date (negative = overdue). None if there is no due date."""
    if not task["due_date"]:
        return None
    due = datetime.strptime(task["due_date"], DATE_FORMAT).date()
    return (due - date.today()).days


def is_overdue(task):
    days = days_left(task)
    return task["status"] != "Completed" and days is not None and days < 0


def due_note(task):
    """Short reminder shown in the table."""
    if task["status"] == "Completed":
        return ""
    days = days_left(task)
    if days is None:
        return ""
    if days < 0:
        return f"OVERDUE ({-days}d)"
    if days == 0:
        return "Due today"
    if days <= DUE_SOON_DAYS:
        return f"Due in {days}d"
    return ""


# ---------------------------------------------------------------
# Input helpers (to validate what the user types)
# ---------------------------------------------------------------
def input_required(prompt):
    """Ask until the user types something that is not empty."""
    while True:
        value = input(prompt).strip()
        if value:
            return value
        print("  This field is required. Please try again.")


def input_int(prompt):
    """Ask until the user types a valid whole number."""
    while True:
        value = input(prompt).strip()
        if value.isdigit():
            return int(value)
        print("  Please enter a valid number.")


def input_date(prompt, allow_blank=True):
    """Ask for a date in YYYY-MM-DD format. Blank is allowed if allow_blank is True."""
    while True:
        value = input(prompt).strip()
        if value == "" and allow_blank:
            return ""
        try:
            datetime.strptime(value, DATE_FORMAT)
            return value
        except ValueError:
            print("  Invalid date. Use the format YYYY-MM-DD (example: 2026-12-25).")


def input_choice(prompt, options, allow_blank=False):
    """Show a numbered list of options and return the chosen one."""
    for number, option in enumerate(options, start=1):
        print(f"    {number}. {option}")
    while True:
        value = input(prompt).strip()
        if value == "" and allow_blank:
            return ""
        if value.isdigit() and 1 <= int(value) <= len(options):
            return options[int(value) - 1]
        print(f"  Please choose a number from 1 to {len(options)}.")


def confirm(prompt):
    """Ask a yes/no question. Returns True for yes."""
    while True:
        value = input(prompt + " (y/n): ").strip().lower()
        if value in ("y", "yes"):
            return True
        if value in ("n", "no"):
            return False
        print("  Please type y or n.")


def pause():
    input("\nPress Enter to continue...")


# ---------------------------------------------------------------
# Display helpers
# ---------------------------------------------------------------
def print_header(title):
    print("\n" + "=" * 75)
    print(title.center(75))
    print("=" * 75)


def print_table(tasks):
    """Show tasks in a simple table."""
    if not tasks:
        print("  No tasks to show.")
        return
    print(f"{'ID':<5}{'Title':<25}{'Priority':<10}{'Status':<13}{'Due Date':<12}{'Reminder'}")
    print("-" * 75)
    for task in tasks:
        title = task["title"] if len(task["title"]) <= 23 else task["title"][:20] + "..."
        due = task["due_date"] if task["due_date"] else "-"
        print(f"{task['id']:<5}{title:<25}{task['priority']:<10}{task['status']:<13}"
              f"{due:<12}{due_note(task)}")
    print(f"\nTotal: {len(tasks)} task(s)")


def print_task_details(task):
    """Show all the details of one task."""
    days = days_left(task)
    due_info = task["due_date"] or "-"
    if days is not None and task["status"] != "Completed":
        if days < 0:
            due_info += f"  (overdue by {-days} day/s)"
        else:
            due_info += f"  ({days} day/s left)"

    print(f"  ID          : {task['id']}")
    print(f"  Title       : {task['title']}")
    print(f"  Description : {task['description'] or '-'}")
    print(f"  Priority    : {task['priority']}")
    print(f"  Status      : {task['status']}")
    print(f"  Due Date    : {due_info}")
    print(f"  Created     : {task['created_at']}")
    print(f"  Last Update : {task['updated_at']}")


# ---------------------------------------------------------------
# C - CREATE
# ---------------------------------------------------------------
def create_task(tasks):
    print_header("CREATE NEW TASK")
    title = input_required("Title: ")
    description = input("Description (optional): ").strip()
    print("Priority:")
    priority = input_choice("Choose priority: ", PRIORITIES)
    due_date = input_date("Due date YYYY-MM-DD (optional, press Enter to skip): ")

    save_for_undo(tasks, f"Create task '{title}'")
    task = {
        "id": next_task_id(tasks),
        "title": title,
        "description": description,
        "priority": priority,
        "status": "Pending",
        "due_date": due_date,
        "created_at": now(),
        "updated_at": now(),
    }
    tasks.append(task)
    save_tasks(tasks)
    print(f"\nTask #{task['id']} was created successfully!")


# ---------------------------------------------------------------
# R - READ
# ---------------------------------------------------------------
def view_all_tasks(tasks):
    print_header("ALL TASKS")
    print_table(tasks)


def view_task_by_id(tasks):
    print_header("VIEW TASK DETAILS")
    if not tasks:
        print("  No tasks yet.")
        return
    task_id = input_int("Enter task ID: ")
    task = find_task(tasks, task_id)
    if task:
        print()
        print_task_details(task)
    else:
        print(f"  Task #{task_id} was not found.")


def view_by_status(tasks):
    print_header("FILTER TASKS BY STATUS")
    status = input_choice("Choose status: ", STATUSES)
    filtered = [task for task in tasks if task["status"] == status]
    print(f"\nTasks with status '{status}':\n")
    print_table(filtered)


def view_by_priority(tasks):
    print_header("FILTER TASKS BY PRIORITY")
    priority = input_choice("Choose priority: ", PRIORITIES)
    filtered = [task for task in tasks if task["priority"] == priority]
    print(f"\nTasks with priority '{priority}':\n")
    print_table(filtered)


def view_sorted(tasks):
    print_header("SORT TASKS")
    options = ["Due date (earliest first)", "Priority (High first)", "Title (A-Z)"]
    choice = input_choice("Sort by: ", options)
    keys = {
        options[0]: lambda t: t["due_date"] or NO_DUE_DATE,
        options[1]: lambda t: PRIORITY_RANK[t["priority"]],
        options[2]: lambda t: t["title"].lower(),
    }
    sorted_tasks = merge_sort(tasks, keys[choice])
    print(f"\nTasks sorted by {choice}:\n")
    print_table(sorted_tasks)


def view_deadlines(tasks):
    print_header("OVERDUE AND DUE SOON")
    overdue = [t for t in tasks if is_overdue(t)]
    due_soon = [t for t in tasks
                if t["status"] != "Completed" and days_left(t) is not None
                and 0 <= days_left(t) <= DUE_SOON_DAYS]
    print("OVERDUE:\n")
    print_table(merge_sort(overdue, lambda t: t["due_date"]))
    print(f"\nDUE WITHIN {DUE_SOON_DAYS} DAYS:\n")
    print_table(merge_sort(due_soon, lambda t: t["due_date"]))


def search_tasks(tasks):
    print_header("SEARCH TASKS")
    keyword = input_required("Enter keyword: ").lower()
    results = [
        task for task in tasks
        if keyword in task["title"].lower() or keyword in task["description"].lower()
    ]
    print(f"\nResults for '{keyword}':\n")
    print_table(results)


def read_menu(tasks):
    while True:
        print_header("VIEW TASKS")
        print("  1. View all tasks")
        print("  2. View task details (by ID)")
        print("  3. Filter by status")
        print("  4. Filter by priority")
        print("  5. Sort tasks")
        print("  6. Overdue and due soon")
        print("  7. Search by keyword")
        print("  0. Back to main menu")
        choice = input("\nEnter your choice: ").strip()

        if choice == "1":
            view_all_tasks(tasks)
        elif choice == "2":
            view_task_by_id(tasks)
        elif choice == "3":
            view_by_status(tasks)
        elif choice == "4":
            view_by_priority(tasks)
        elif choice == "5":
            view_sorted(tasks)
        elif choice == "6":
            view_deadlines(tasks)
        elif choice == "7":
            search_tasks(tasks)
        elif choice == "0":
            return
        else:
            print("  Invalid choice.")
            continue
        pause()


# ---------------------------------------------------------------
# U - UPDATE
# ---------------------------------------------------------------
def update_task(tasks):
    print_header("UPDATE TASK")
    if not tasks:
        print("  No tasks to update.")
        return
    print_table(tasks)
    task_id = input_int("\nEnter the ID of the task to update: ")
    task = find_task(tasks, task_id)
    if not task:
        print(f"  Task #{task_id} was not found.")
        return

    print("\nCurrent details:")
    print_task_details(task)
    print("\nType the new value, or just press Enter to keep the current value.\n")

    new_title = input(f"Title [{task['title']}]: ").strip()
    new_description = input(f"Description [{task['description'] or '-'}]: ").strip()
    print(f"Priority [{task['priority']}]:")
    new_priority = input_choice("Choose priority (Enter to keep): ", PRIORITIES, allow_blank=True)
    print(f"Status [{task['status']}]:")
    new_status = input_choice("Choose status (Enter to keep): ", STATUSES, allow_blank=True)
    new_due = input_date(f"Due date [{task['due_date'] or '-'}] (Enter to keep): ")

    if not any([new_title, new_description, new_priority, new_status, new_due]):
        print("\nNo changes made.")
        return

    save_for_undo(tasks, f"Update task #{task_id}")
    if new_title:
        task["title"] = new_title
    if new_description:
        task["description"] = new_description
    if new_priority:
        task["priority"] = new_priority
    if new_status:
        task["status"] = new_status
    if new_due:
        task["due_date"] = new_due
    task["updated_at"] = now()

    save_tasks(tasks)
    print(f"\nTask #{task_id} was updated successfully!")


def mark_completed(tasks):
    print_header("MARK TASK AS COMPLETED")
    pending = [task for task in tasks if task["status"] != "Completed"]
    if not pending:
        print("  All tasks are already completed (or there are no tasks).")
        return
    print_table(pending)
    task_id = input_int("\nEnter the ID of the task to mark as completed: ")
    task = find_task(tasks, task_id)
    if not task:
        print(f"  Task #{task_id} was not found.")
        return
    if task["status"] == "Completed":
        print(f"  Task #{task_id} is already completed.")
        return
    save_for_undo(tasks, f"Complete task #{task_id}")
    task["status"] = "Completed"
    task["updated_at"] = now()
    save_tasks(tasks)
    print(f"\nTask #{task_id} is now marked as Completed!")


# ---------------------------------------------------------------
# D - DELETE
# ---------------------------------------------------------------
def delete_task(tasks):
    print_header("DELETE TASK")
    if not tasks:
        print("  No tasks to delete.")
        return
    print_table(tasks)
    task_id = input_int("\nEnter the ID of the task to delete: ")
    task = find_task(tasks, task_id)
    if not task:
        print(f"  Task #{task_id} was not found.")
        return

    print()
    print_task_details(task)
    if confirm("\nAre you sure you want to delete this task?"):
        save_for_undo(tasks, f"Delete task #{task_id} '{task['title']}'")
        tasks.remove(task)
        save_tasks(tasks)
        print(f"\nTask #{task_id} was deleted. (You can still undo this.)")
    else:
        print("\nDelete cancelled.")


# ---------------------------------------------------------------
# What should I do next?
# ---------------------------------------------------------------
def what_to_do_next(tasks):
    print_header("WHAT SHOULD I DO NEXT?")
    not_done = [task for task in tasks if task["status"] != "Completed"]
    if not not_done:
        print("  No tasks left. Great job!")
        return

    ranked = merge_sort(not_done, urgency_key)
    top = ranked[:3]
    print("Ranked by: overdue first -> High priority -> earliest due date\n")
    print_table(top)

    first = top[0]
    print(f"\nRecommended: work on #{first['id']} '{first['title']}' first.")
    if first["status"] == "Pending" and confirm("Start this task now (set to In Progress)?"):
        save_for_undo(tasks, f"Start task #{first['id']}")
        first["status"] = "In Progress"
        first["updated_at"] = now()
        save_tasks(tasks)
        print(f"Task #{first['id']} is now In Progress.")


# ---------------------------------------------------------------
# Undo
# ---------------------------------------------------------------
def undo_last_action(tasks):
    print_header("UNDO LAST ACTION")
    if undo_stack.is_empty():
        print("  Nothing to undo.")
        return
    action, _ = undo_stack.peek()
    if confirm(f"Undo '{action}'?"):
        action, old_tasks = undo_stack.pop()
        tasks[:] = old_tasks          # put back the saved copy
        save_tasks(tasks)
        print(f"\nUndone: {action}")
    else:
        print("\nUndo cancelled.")


# ---------------------------------------------------------------
# Main menu
# ---------------------------------------------------------------
def show_summary(tasks):
    total = len(tasks)
    done = sum(1 for task in tasks if task["status"] == "Completed")
    overdue = sum(1 for task in tasks if is_overdue(task))
    due_today = sum(1 for task in tasks
                    if task["status"] != "Completed" and days_left(task) == 0)
    print(f"  Tasks: {total} total | {done} completed | {total - done} not yet done")
    if overdue or due_today:
        print(f"  Reminder: {overdue} overdue, {due_today} due today")


def main():
    tasks = load_tasks()

    while True:
        print_header("TASK MANAGER")
        show_summary(tasks)
        print()
        print("  1. Create a task")
        print("  2. View tasks")
        print("  3. Update a task")
        print("  4. Mark a task as completed")
        print("  5. Delete a task")
        print("  6. What should I do next?")
        print("  7. Undo last action")
        print("  0. Exit")
        choice = input("\nEnter your choice: ").strip()

        if choice == "1":
            create_task(tasks)
        elif choice == "2":
            read_menu(tasks)
            continue
        elif choice == "3":
            update_task(tasks)
        elif choice == "4":
            mark_completed(tasks)
        elif choice == "5":
            delete_task(tasks)
        elif choice == "6":
            what_to_do_next(tasks)
        elif choice == "7":
            undo_last_action(tasks)
        elif choice == "0":
            print("\nThank you for using Task Manager. Goodbye!")
            break
        else:
            print("  Invalid choice. Please enter a number from the menu.")
            continue
        pause()


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\nProgram closed. Goodbye!")
