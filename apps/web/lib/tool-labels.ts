type Labels = { done: string; failed: string };

const LABELS: Record<string, Labels> = {
  search_knowledge_base: {
    done: "Read the hotel rules",
    failed: "Could not read the hotel rules",
  },
  check_rooms: {
    done: "Checked which rooms are free",
    failed: "Could not check the rooms",
  },
  book_room: { done: "Saved the booking", failed: "Did not book yet" },
  find_booking: { done: "Found the booking", failed: "Did not find the booking" },
  change_booking: { done: "Changed the booking", failed: "Did not change the booking yet" },
  cancel_booking: { done: "Cancelled the booking", failed: "Did not cancel the booking yet" },
  escalate_to_human: { done: "Called the team", failed: "Could not reach the team" },
};

export function toolLabel(name: string, status: string): string {
  const failed = status !== "success";
  const labels = LABELS[name];
  if (labels) return failed ? labels.failed : labels.done;
  return `${failed ? "Could not use" : "Used"} ${name.replace(/_/g, " ")}`;
}
