from views.planned import show

show(
    "Price agent",
    "Finds products that are priced too low and suggests a new price. You decide; it changes nothing in the shop.",
    [
        "Which prices should I raise?",
        "What is the lowest price without a loss?",
        "What does a 10% discount cost me?",
    ],
    [
        "Sales, product cost and gross margin",
        "Break-even rule: purchase price × 1.19, plus payment fee",
        "Stock and selling prices per day since 2 December 2026 (variants since 25 December)",
    ],
    ["Competitor prices"],
)
