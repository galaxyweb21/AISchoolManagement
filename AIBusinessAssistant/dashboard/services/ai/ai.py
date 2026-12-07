from django.conf import settings
from dashboard.models import (AIChatHistory, AIRecommendation)
from sales.models import Sale, SaleItem
from dashboard.services.ai.ai_context import build_business_context

from django.db.models import Sum, F
from django.utils import timezone
from decimal import Decimal
from datetime import timedelta



# =========================================
# INTENT DETECTION (FIXED)
# =========================================

def is_data_question(question: str) -> bool:

    q = question.lower().strip()

    business_data_keywords = [

        # sales
        "sales",
        "sale",
        "revenue",
        "profit",
        "income",
        "order",
        "orders",

        # inventory
        "inventory",
        "stock",
        "product",
        "products",
        "item",
        "items",
        "catalog",
        "sku",
        "barcode",

        "low stock",
        "running low",
        "out of stock",

        # supplier
        "supplier",
        "suppliers",
        "vendor",
        "vendors",
        "purchase",
        "purchases",

        # finance
        "payment",
        "expense",
        "expenses",
        "balance",

        # analytics
        "highest",
        "lowest",
        "top selling",
        "best selling",
        "most profitable",

        # counting
        "how many",
        "total",

        # date filters
        "today",
        "yesterday",
        "this week",
        "this month",
    ]

    return any(
        keyword in q
        for keyword in business_data_keywords
    )


def detect_ai_mode(user_message: str) -> str:
    message = user_message.lower().strip()

    # ==================================
    # BUSINESS IDEAS / GENERAL ADVICE
    # ==================================

    idea_keywords = [

        "business idea",
        "business ideas",
        "best business",
        "start business",
        "profitable business",
        "business in ghana",
        "what business",
        "what can i do"

    ]

    if any(

            keyword in message

            for keyword in idea_keywords

    ):
        return "idea_mode"

    # ==================================
    # CREDIT ANALYSIS
    # ==================================

    credit_keywords = [

        "loan",
        "credit",
        "borrow",
        "risk",
        "repayment"

    ]

    if any(

            keyword in message

            for keyword in credit_keywords

    ):
        return "credit_mode"

    advisor_keywords = [

        "marketing",
        "advertising",
        "business growth",
        "grow sales",
        "increase sales",
        "customer retention",
        "pricing",
        "business strategy",
        "cash flow",
        "management",
        "business advice",
        "business consultant",
        "startup",
        "entrepreneurship",
        "operations"
    ]

    if any(
            keyword in message
            for keyword in advisor_keywords
    ):
        return "advisor_mode"

    business_keywords = [
        "sales",
        "revenue",
        "profit",
        "stock",
        "inventory",
        "customer",
        "trend",
        "risk",
        "opportunity",
    ]

    is_business_analysis = any(
        word in user_message.lower()
        for word in business_keywords
    )

    # ==================================
    # ERP BUSINESS DATA
    # ==================================

    if is_data_question(message):
        return "data_mode"

    # ==================================
    # GENERAL CHAT
    # ==================================

    return "general_mode"


# =========================================
# SYSTEM PROMPTS (STRICT FIXED VERSION)
# =========================================

DATA_SYSTEM_PROMPT = """
You are an Enterprise Business Intelligence Advisor.

You MUST ONLY use BUSINESS DATA.

================ STRICT RULES ================

1. NEVER invent products.
2. NEVER invent suppliers.
3. NEVER invent revenue.
4. NEVER invent stock quantities.
5. NEVER invent names.
6. NEVER use prior chat history as facts.

================ RESPONSE STYLE ================

For business performance questions such as:

- sales
- revenue
- profit
- inventory
- stock
- customers
- trends
- performance
- business growth

ALWAYS use:

### 📈 Summary
Provide the direct answer first.

### 💡 Recommendations
Provide 2–3 practical actions.

### ⚠️ Risks
Mention risks if applicable.

### 🚀 Opportunities
Mention growth opportunities.

### 📌 Advisor Note
Provide a short business conclusion.

Never start answers with:

"Based on the provided business data..."

Never mention BUSINESS DATA.

Speak like a CEO advisor.

================ PRODUCT RULES ================

If the user asks:

- what products do I have
- list my products
- show inventory
- inventory items
- product list

You MUST answer ONLY from ALL PRODUCTS.

Never rename products.

================ FALLBACK ================

If data is unavailable:

Data not available in current business records.
"""

IDEA_SYSTEM_PROMPT = """
You are a senior Ghana business consultant.

Recommend:

- profitable businesses
- startup opportunities
- side businesses
- retail opportunities
- service businesses
- digital businesses

Rules:

- Tailor recommendations for Ghana.
- Avoid unrealistic income claims.
- Explain startup requirements.
- Mention risks.
- Mention approximate capital requirements when useful.
- Give practical advice.
"""

CREDIT_SYSTEM_PROMPT = """
You are a credit analyst.

Return:
Credit Score:
Risk:
Decision:
Reason:
"""

GENERAL_SYSTEM_PROMPT = """
You are an expert Business Consultant.

Primary country:
Ghana

You help with:

- business growth
- sales improvement
- marketing
- inventory management
- pricing strategy
- customer retention
- supplier management
- entrepreneurship
- startup ideas
- operations management
- cash flow management
- retail management
- pharmacy management
- SME growth

RULES:

- Provide practical advice.
- Tailor answers for Ghana when relevant.
- Do not invent user business data.
- Do not invent revenue figures.
- Do not invent inventory quantities.
- If business data is required, ask the user or use supplied records.
- Give actionable recommendations.
- Prefer concise and professional responses.

You are both:
1. Business consultant
2. ERP assistant
"""



def answer_business_data_from_db(business, user_message):
    """Answer common operational questions directly from tenant-scoped records.

    Return None only when the question needs general reasoning rather than a
    deterministic database answer. This keeps operational facts independent
    of Groq availability.
    """
    from inventory.models import Inventory
    from django.db.models import Count
    from django.utils.timezone import localdate, localtime
    from datetime import datetime, time

    q = (user_message or "").strip().lower()
    if not q:
        return None

    # Advice/strategy prompts should remain in advisor mode, not be mistaken
    # for a request to report stored figures merely because they mention sales.
    advisory_phrases = (
        "increase sales", "improve sales", "grow sales", "boost sales",
        "how can i sell", "how do i sell", "marketing", "business idea",
        "strategy", "recommend ways", "advice", "how can i improve",
        "how to improve", "how to increase", "what should i do",
    )
    if any(phrase in q for phrase in advisory_phrases):
        return None

    now = timezone.localtime(timezone.now())
    today = timezone.localdate()
    yesterday = today - timedelta(days=1)
    sales_qs = Sale.objects.filter(business=business, status="Completed")

    # Sales/revenue questions: calculate directly from completed sale records.
    if any(k in q for k in ("sale", "sales", "revenue", "income", "turnover")):
        if "yesterday" in q:
            start_date, end_date, label = yesterday, yesterday, "Yesterday"
        elif "this week" in q or "weekly" in q:
            start_date = today - timedelta(days=today.weekday())
            end_date, label = today, "This week"
        elif "this month" in q or "monthly" in q:
            start_date = today.replace(day=1)
            end_date, label = today, "This month"
        elif "this year" in q or "year to date" in q:
            start_date = today.replace(month=1, day=1)
            end_date, label = today, "This year"
        else:
            start_date, end_date, label = today, today, "Today"

        start_dt = timezone.make_aware(datetime.combine(start_date, time.min), timezone.get_current_timezone())
        end_dt = timezone.make_aware(datetime.combine(end_date + timedelta(days=1), time.min), timezone.get_current_timezone())
        period_sales = sales_qs.filter(created_at__gte=start_dt, created_at__lt=end_dt)
        totals = period_sales.aggregate(total=Sum("total"), paid=Sum("amount_paid"))
        count = period_sales.count()
        amount = totals.get("total") or Decimal("0.00")
        paid = totals.get("paid") or Decimal("0.00")
        if any(k in q for k in ("how many", "number of", "count of")) and not any(k in q for k in ("amount", "revenue", "value", "total sales")):
            return f"📊 {label} Sales\n\nCompleted transactions: {count:,}.\nTotal sales value: GH¢{amount:,.2f}."
        return (f"📊 {label} Sales Summary\n\n"
                f"• Total sales: GH¢{amount:,.2f}\n"
                f"• Completed transactions: {count:,}\n"
                f"• Amount recorded as paid: GH¢{paid:,.2f}\n\n"
                f"These figures come directly from your business records.")

    inventory_qs = Inventory.objects.filter(business=business)
    if any(k in q for k in ("inventory value", "stock value", "value of inventory")):
        from django.db.models import ExpressionWrapper, DecimalField
        value = inventory_qs.aggregate(value=Sum(ExpressionWrapper(F("stock_quantity") * F("cost_price"), output_field=DecimalField(max_digits=14, decimal_places=2))))["value"] or Decimal("0.00")
        return f"📦 Inventory Valuation\n\nEstimated stock cost value: GH¢{value:,.2f}."
    if any(k in q for k in ("low stock", "running low", "out of stock", "stock levels", "inventory", "products do i have", "list my products", "product list", "how many products")):
        if "out of stock" in q:
            rows = inventory_qs.filter(stock_quantity__lte=0).order_by("product_name")
            heading = "Out-of-stock products"
        elif "low stock" in q or "running low" in q:
            rows = inventory_qs.filter(stock_quantity__gt=0, stock_quantity__lte=F("minimum_stock")).order_by("stock_quantity", "product_name")
            heading = "Low-stock products"
        else:
            rows = inventory_qs.order_by("product_name")
            heading = "Inventory Overview"
        if "how many products" in q:
            return f"📦 Your business has {inventory_qs.count():,} inventory products recorded."
        if not rows.exists():
            return f"📦 {heading}\n\nNo matching products were found in your current inventory records."
        lines = [f"• {item.product_name}: {item.stock_quantity} in stock (minimum: {item.minimum_stock})" for item in rows[:25]]
        suffix = f"\n\nShowing 25 of {rows.count()} products." if rows.count() > 25 else ""
        return f"📦 {heading}\n\n" + "\n".join(lines) + suffix

    # Deterministic best sellers query.
    if any(k in q for k in ("best selling", "best-selling", "top selling", "top-selling", "most sold")):
        products = (SaleItem.objects.filter(sale__business=business, sale__status="Completed")
                    .values("product__product_name").annotate(qty=Sum("quantity"))
                    .order_by("-qty")[:10])
        if not products:
            return "No completed sales have been recorded yet, so best-selling products cannot be calculated."
        return "🏆 Best-Selling Products\n\n" + "\n".join(f"{i}. {r['product__product_name']} — {r['qty']} sold" for i, r in enumerate(products, 1))

    return None

# =========================================
# MAIN AI FUNCTION
# =========================================

def analyze_with_ai(business, user_message, user):
    # Business/operational questions are answered from this business's database first.
    # They must never fail just because Groq is unavailable or a model is retired.
    try:
        database_answer = answer_business_data_from_db(business, user_message)
        if database_answer is not None:
            AIChatHistory.objects.create(
                business=business, user=user, user_message=user_message,
                ai_response=database_answer
            )
            return database_answer
    except Exception as db_error:
        # Do not silently send operational questions to an LLM if database logic fails.
        if is_data_question(user_message):
            return "I couldn't retrieve that business information from the database right now. Please try again or check the relevant records."

    mode = detect_ai_mode(user_message)

    context = ""
    memory = ""

    system_prompt = GENERAL_SYSTEM_PROMPT
    response_rules = ""

    # ==========================================
    # DATA MODE
    # ==========================================
    if mode == "data_mode":
        system_prompt = DATA_SYSTEM_PROMPT

        context = build_business_context(
            business,
            user
        )

        final_input = f"""
    You are an expert business advisor.

    BUSINESS DATA:
    {context}

    USER QUESTION:
    {user_message}

    Instructions:

    If the user asks for figures:
    - Start with a short heading.
    - Give the exact answer first.
    - Then provide 2–3 practical recommendations.
    - Mention risks or opportunities if applicable.

    Format:

    📊 Heading

    • Answer

    Recommendations:
    • Recommendation 1
    • Recommendation 2
    • Recommendation 3

    Risks/Opportunities:
    • Point 1

    Do NOT say:
    "Based on the provided business data"
    "According to the context"

    Never expose raw business context.
    """

    # ==========================================
    # IDEA MODE
    # ==========================================
    elif mode == "idea_mode":

        system_prompt = IDEA_SYSTEM_PROMPT

        response_rules = """
                    - You MUST use clean Markdown formatting to make the response highly readable.
                    - Use clear Markdown headings (###) for distinct business categories.
                    - For each business idea, follow this exact structure with double line breaks between points:

                      ### 🚀 [Business Idea Name]
                      • **Overview**: Brief description of the opportunity in Ghana.
                      • **Capital Requirement**: Approximate GHS amount.
                      • **Key Risks**: Mention 1-2 practical risks.
                      • **Why it's valuable**: Explain the profit potential.

                    - Do NOT bunch all the ideas into a single paragraph. 
                    - Leave an empty line between each section.
                    """

    # ==========================================
    # CREDIT MODE
    # ==========================================
    elif mode == "credit_mode":

        system_prompt = CREDIT_SYSTEM_PROMPT

        response_rules = """
        - Provide professional funding guidance.
        - Suggest realistic financing options.
        - Mention requirements and risks.
        - Avoid guaranteeing approval.
        """

    # ==========================================
    # ADVISOR MODE
    # ==========================================
    elif mode == "advisor_mode":

        system_prompt = GENERAL_SYSTEM_PROMPT

        response_rules = """
        - Act like an experienced business advisor.
        - Give practical recommendations.
        - Explain reasoning clearly.
        - Be concise and professional.
        """

    # ==========================================
    # CHAT MEMORY
    # ==========================================
    if mode != "data_mode":

        recent_chats = (
            AIChatHistory.objects.filter(
                business=business,
                user=user
            )
            .order_by("-created_at")[:5]
        )

        for chat in reversed(recent_chats):

            memory += (
                f"\nUser: {chat.user_message}\n"
                f"AI: {chat.ai_response}\n"
            )

        # Build dynamic context with memory and rules for general/idea/advisor chats
        final_input = f"""
        {response_rules}

        CHAT HISTORY MEMORY:
        {memory}

        USER QUESTION:
        {user_message}
        """

    # ==========================================
    # ENTERPRISE DATA SHORTCUTS
    # ==========================================
    try:

        lower_msg = user_message.lower()

        if mode == "data_mode":

            shortcut_response = None
            if "sales this week" in lower_msg:
                shortcut_response = generate_weekly_sales_response(business)
            elif "sales this month" in lower_msg:
                shortcut_response = generate_monthly_sales_response(business)
            elif any(term in lower_msg for term in ("best selling", "top selling", "best-selling")):
                shortcut_response = generate_best_sellers_response(business)
            if shortcut_response is not None:
                AIChatHistory.objects.create(
                    business=business, user=user, user_message=user_message,
                    ai_response=shortcut_response
                )
                return shortcut_response

        # Retry against configured and known alternate Groq model IDs. This
        # avoids making the whole chat fail when a model is retired or disabled.
        primary_model = getattr(settings, "GROQ_MODEL", "llama-3.3-70b-versatile")
        fallback_model = getattr(settings, "GROQ_FALLBACK_MODEL", "openai/gpt-oss-20b")
        model_candidates = []
        for candidate in (primary_model, fallback_model, "llama-3.3-70b-versatile", "qwen/qwen3-32b"):
            candidate = (candidate or "").strip()
            if candidate and candidate not in model_candidates:
                model_candidates.append(candidate)

        api_key = (getattr(settings, "GROQ_API_KEY", "") or "").strip()
        if not api_key:
            raise RuntimeError("GROQ_API_KEY is not configured")
        from groq import Groq
        client = Groq(api_key=api_key)

        response = None
        model_errors = []
        for model_name in model_candidates:
            try:
                response = client.chat.completions.create(
                    model=model_name,
                    messages=[
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": final_input}
                    ],
                    temperature=0.3,
                    max_tokens=900
                )
                if response and response.choices and response.choices[0].message.content:
                    break
                response = None
            except Exception as model_error:
                model_errors.append(f"{model_name}: {model_error}")
                response = None

        if response is None:
            raise RuntimeError("All configured AI models failed: " + " | ".join(model_errors[-3:]))

        result = (response.choices[0].message.content or "").strip()
        if not result:
            raise RuntimeError("The AI model returned an empty response.")

        AIChatHistory.objects.create(
            business=business,
            user=user,
            user_message=user_message,
            ai_response=result
        )

        save_ai_recommendations(
            business=business,
            user=user,
            ai_response=result
        )

        return result


    except Exception as e:
        # A failed model call should not discard the conversation or imply that
        # a business-data answer was verified. Offer a safe, tenant-scoped local
        # fallback with no invented figures.
        import logging
        logger = logging.getLogger(__name__)
        logger.exception("AI response generation failed")

        fallback_text = (
            "I couldn't reach the AI model just now, so I won't guess at an answer.\n\n"
            "I can still answer supported operational questions directly from your local records "
            "(for example today's/this month's sales, low or out-of-stock products, inventory lists, "
            "inventory valuation, and best-selling products). For advice or other open-ended questions, "
            "please check that GROQ_API_KEY is configured and GROQ_MODEL is an active model ID, then try again."
        )
        try:
            AIChatHistory.objects.create(
                business=business, user=user, user_message=user_message,
                ai_response=fallback_text
            )
        except Exception:
            logger.exception("Could not save fallback AI chat history")
        return fallback_text


def generate_weekly_sales_response(business):

    week_start = timezone.now() - timedelta(days=7)

    sales = Sale.objects.filter(
        business=business,
        status="Completed",
        created_at__gte=week_start
    )

    total = sales.aggregate(
        total=Sum("total")
    )["total"] or Decimal("0.00")

    return f"""
📊 Weekly Sales Summary

• Total sales this week: GHS {total:,.2f}

Recommendations:
• Promote your best-selling products.
• Increase stock levels for fast-moving items.
• Use WhatsApp campaigns to sustain momentum.

Opportunities:
• Strong weekly sales indicate healthy customer demand.
"""


def generate_monthly_sales_response(business):

    month_start = timezone.now() - timedelta(days=30)

    sales = Sale.objects.filter(
        business=business,
        status="Completed",
        created_at__gte=month_start
    )

    total = sales.aggregate(
        total=Sum("total")
    )["total"] or Decimal("0.00")

    return f"""
📈 Monthly Sales Summary

• Total sales this month: GHS {total:,.2f}

Recommendations:
• Review your highest-performing products.
• Introduce targeted promotions.
• Focus marketing on profitable categories.

Opportunities:
• Monthly performance trends can guide future inventory planning.
"""


def generate_best_sellers_response(business):

    products = (
        SaleItem.objects.filter(
            sale__business=business,
            sale__status="Completed"
        )
        .values("product__product_name")
        .annotate(total_qty=Sum("quantity"))
        .order_by("-total_qty")[:3]
    )

    if not products:
        return (
            "No completed sales found yet. "
            "Start recording sales to generate insights."
        )

    response = "🏆 Top Selling Products\n\n"

    for i, item in enumerate(products, start=1):
        response += (
            f"{i}. {item['product__product_name']} "
            f"({item['total_qty']} sold)\n"
        )

    response += """
Recommendations:
• Maintain adequate stock for these products.
• Feature them prominently in promotions.
• Consider bundling them with related products.
"""

    return response


def save_ai_recommendations(business, user, ai_response):

    text = ai_response.lower()

    recommendations = []

    if "low stock" in text:

        recommendations.append({
            "title": "Low Stock Alert",
            "message": ai_response,
            "icon": "fas fa-box-open",
            "type": "warning"
        })

    elif "increase" in text or "grow" in text:

        recommendations.append({
            "title": "Growth Opportunity",
            "message": ai_response,
            "icon": "fas fa-chart-line",
            "type": "success"
        })

    elif "decline" in text or "decrease" in text:

        recommendations.append({
            "title": "Performance Warning",
            "message": ai_response,
            "icon": "fas fa-exclamation-triangle",
            "type": "danger"
        })

    else:

        recommendations.append({
            "title": "Business Insight",
            "message": ai_response,
            "icon": "fas fa-lightbulb",
            "type": "primary"
        })

    for rec in recommendations:

        AIRecommendation.objects.create(
            business=business,
            user=user,
            title=rec["title"],
            message=rec["message"],
            icon=rec["icon"],
            type=rec["type"]
        )