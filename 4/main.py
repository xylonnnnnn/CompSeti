import os
import json

from datetime import datetime, timezone
from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel
from selenium import webdriver
from selenium.common.exceptions import NoSuchElementException
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from sqlalchemy import Column, DateTime, Integer, Text, create_engine, select
from sqlalchemy.orm import declarative_base, sessionmaker
from webdriver_manager.chrome import ChromeDriverManager
from selenium.webdriver.chrome.service import Service


DATABASE_URL = os.getenv("DATABASE_URL", "postgresql+psycopg://postgres:postgres@127.0.0.1:5433/parser_db")


engine = create_engine(DATABASE_URL, future=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)
Base = declarative_base()

app = FastAPI(title="Parser API")


class Quote(Base):
    __tablename__ = "quotes"

    id = Column(Integer, primary_key=True)
    source_url = Column(Text, nullable=False)
    quote = Column(Text, nullable=False)
    author = Column(Text, nullable=False)
    tags = Column(Text, nullable=False)
    author_url = Column(Text, nullable=False)
    page = Column(Integer, nullable=False)
    parsed_at = Column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))


class QuoteOut(BaseModel):
    id: int
    source_url: str
    quote: str
    author: str
    tags: str
    author_url: str
    page: int
    parsed_at: datetime

    class Config:
        from_attributes = True


def init_db():
    Base.metadata.create_all(bind=engine)


def build_driver():
    options = Options()
    options.add_argument("--headless=new")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--disable-blink-features=AutomationControlled")

    return webdriver.Chrome(
        service=Service(ChromeDriverManager().install()),
        options=options,
    )


def parse_quotes(url: str, max_pages: int) -> list[dict]:
    driver = build_driver()
    items = []
    current_url = url
    page_num = 1

    try:
        while current_url and page_num <= max_pages:
            driver.get(current_url)

            quote_blocks = driver.find_elements(By.CSS_SELECTOR, "div.quote")
            for block in quote_blocks:
                try:
                    quote = block.find_element(By.CSS_SELECTOR, "span.text").text.strip()
                    author = block.find_element(By.CSS_SELECTOR, "small.author").text.strip()
                    tag_elements = block.find_elements(By.CSS_SELECTOR, "div.tags a.tag")
                    tags = ", ".join(tag.text.strip() for tag in tag_elements if tag.text.strip())

                    try:
                        author_href = block.find_element(By.CSS_SELECTOR, "a[href*='/author/']").get_attribute("href") or ""
                    except NoSuchElementException:
                        author_href = ""

                    items.append(
                        {
                            "source_url": current_url,
                            "quote": quote,
                            "author": author,
                            "tags": tags,
                            "author_url": author_href,
                            "page": page_num,
                        }
                    )
                except NoSuchElementException:
                    continue

            try:
                next_href = driver.find_element(By.CSS_SELECTOR, "li.next a").get_attribute("href")
                current_url = next_href
            except NoSuchElementException:
                break

            page_num += 1

    finally:
        driver.quit()

    return items


def save_quotes(items: list[dict]) -> int:
    if not items:
        return 0

    parsed_at = datetime.now(timezone.utc)

    with SessionLocal() as session:
        rows = [
            Quote(
                source_url=item["source_url"],
                quote=item["quote"],
                author=item["author"],
                tags=item["tags"],
                author_url=item["author_url"],
                page=item["page"],
                parsed_at=parsed_at,
            )
            for item in items
        ]
        session.add_all(rows)
        session.commit()
        return len(rows)


def save_to_json(items: list[dict], filename: str = "output.json") -> None:
    with open(filename, "w", encoding="utf-8") as f:
        json.dump(items, f, ensure_ascii=False, indent=2)

@app.on_event("startup")
def startup():
    init_db()


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/parse")
def parse(url: str, max_pages: int = Query(5, ge=1, le=100)):
    try:
        items = parse_quotes(url=url, max_pages=max_pages)
        save_to_json(items)
        inserted = save_quotes(items)

        return {
            "status": "ok",
            "requested_url": url,
            "parsed_rows": len(items),
            "inserted_rows": inserted,
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"parse error: {str(e)}")


@app.get("/quotes", response_model=list[QuoteOut])
def get_quotes(limit: int = Query(100, ge=1, le=1000)):
    with SessionLocal() as session:
        stmt = select(Quote).order_by(Quote.id.desc()).limit(limit)
        rows = session.execute(stmt).scalars().all()
        return rows