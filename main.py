import os
import json
from typing import List, Optional
from fastapi import FastAPI, Depends, Query
from fastapi.responses import HTMLResponse
from pydantic import BaseModel
from sqlalchemy import create_engine, Column, Integer, String, Text, or_
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, Session
import uvicorn

# ==========================================
# 1. НАЛАШТУВАННЯ БАЗИ ДАНИХ (SQLite + SQLAlchemy)
# ==========================================
DATABASE_URL = "sqlite:///./mou402.db"

engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


# Модель таблиці хвороб у БД
class DiseaseModel(Base):
    __tablename__ = "diseases"

    id = Column(Integer, primary_key=True, index=True)
    article = Column(Integer, unique=True, index=True)
    title = Column(String(50), nullable=False)
    category = Column(String(200), index=True)
    name = Column(String(300), nullable=False)
    keywords = Column(Text, nullable=False)  # Зберігаємо як CSV або JSON string
    degree_a_cond = Column(Text, nullable=False)
    degree_a_status = Column(String(100), default="UNFIT")
    degree_b_cond = Column(Text, nullable=False)
    degree_b_status = Column(String(100), default="LIMITED")
    degree_v_cond = Column(Text, nullable=False)
    degree_v_status = Column(String(100), default="FIT")


Base.metadata.create_all(bind=engine)


# Залежність для отримання сесії БД
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# ==========================================
# 2. PYDANTIC СХЕМИ (Для API запитів та відповідей)
# ==========================================
class DegreeSchema(BaseModel):
    condition: str
    status: str


class DegreesGroupSchema(BaseModel):
    a: DegreeSchema
    b: DegreeSchema
    v: DegreeSchema


class DiseaseSchema(BaseModel):
    id: int
    article: int
    title: str
    category: str
    name: str
    keywords: List[str]
    degrees: DegreesGroupSchema

    class Config:
        from_attributes = True


# ==========================================
# 3. FASTAPI ФРЕЙМВОРК ТА ЕНДПОІНТИ
# ==========================================
app = FastAPI(
    title="Наказ МОУ № 402 API",
    description="Backend API та веб-сервіс для пошуку статей ВЛК з використанням SQLite БД",
    version="2.0.0"
)


# Первинне наповнення БД при старті
@app.on_event("startup")
def seed_database():
    db = SessionLocal()
    if db.query(DiseaseModel).count() == 0:
        initial_data = [
            {
                "article": 1,
                "title": "Стаття 1",
                "category": "I. Інфекційні та паразитарні хвороби",
                "name": "Кишкові інфекційні хвороби, бактеріальні зоонози, вірусні хвороби",
                "keywords": "інфекція, холера, сальмонельоз, дизентерія, вірус, кишкові",
                "degree_a_cond": "Тяжкі форми, що важко піддаються лікуванню",
                "degree_b_cond": "Середнього ступеня тяжкості, рецидивний перебіг",
                "degree_v_cond": "Легкі форми або стани після перенесених гострих хвороб"
            },
            {
                "article": 4,
                "title": "Стаття 4",
                "category": "I. Інфекційні та паразитарні хвороби",
                "name": "Вірусні гепатити (A, B, C, D, E)",
                "keywords": "гепатит, печінка, вірус гепатиту, гепатит с, гепатит b",
                "degree_a_cond": "Стійкі тяжкі порушення функцій печінки або печінкова недостатність",
                "degree_b_cond": "З помірним порушенням функцій печінки, частими загостреннями",
                "degree_v_cond": "З незначним порушенням функцій або без порушень"
            },
            {
                "article": 23,
                "title": "Стаття 23",
                "category": "V. Розлади психіки та поведінки",
                "name": "Невротичні, зв'язані зі стресом розлади (ПТСР, депресія)",
                "keywords": "птср, депресія, невроз, стрес, психіка, паніка, тривожність",
                "degree_a_cond": "Різко виражені, тривалі або затяжні хронічні прояви",
                "degree_b_cond": "Помірні, часті повторні хворобливі прояви",
                "degree_v_cond": "Незначно виражені, короткотривалі розлади"
            },
            {
                "article": 39,
                "title": "Стаття 39",
                "category": "IX. Хвороби системи кровообігу",
                "name": "Гіпертонічна хвороба (підвищений артеріальний тиск)",
                "keywords": "тиск, гіпертонія, високий тиск, серце, криз",
                "degree_a_cond": "Гіпертонічна хвороба III стадії",
                "degree_b_cond": "Гіпертонічна хвороба II стадії",
                "degree_v_cond": "Гіпертонічна хвороба I стадії"
            },
            {
                "article": 64,
                "title": "Стаття 64",
                "category": "XIII. Хвороби кістково-м'язової системи",
                "name": "Деформації стопи: плоскостопість, вальгусна деформація",
                "keywords": "плоскостопість, стопи, ноги, вальгус, деформація стопи",
                "degree_a_cond": "Плоскостопість 3 ступеня з вальгусною деформацією",
                "degree_b_cond": "Плоскостопість 3 ступеня з помірним порушенням функцій",
                "degree_v_cond": "Плоскостопість 1-2 ступеня"
            }
        ]
        for item in initial_data:
            db_item = DiseaseModel(**item)
            db.add(db_item)
        db.commit()
    db.close()


# REST API: Отримання списку хвороб з пошуком та фільтрацією
@app.get("/api/diseases", response_model=List[DiseaseSchema])
def get_diseases(
        q: Optional[str] = Query(None, description="Пошуковий запит (назва, діагноз, стаття)"),
        category: Optional[str] = Query(None, description="Фільтр за категорією"),
        db: Session = Depends(get_db)
):
    query = db.query(DiseaseModel)

    if category and category != "ALL":
        query = query.filter(DiseaseModel.category == category)

    if q:
        search_str = f"%{q.strip().lower()}%"
        query = query.filter(
            or_(
                DiseaseModel.name.ilike(search_str),
                DiseaseModel.title.ilike(search_str),
                DiseaseModel.keywords.ilike(search_str)
            )
        )

    results = query.all()

    # Форматуємо відповідь під Pydantic схему
    output = []
    for item in results:
        keywords_list = [k.strip() for k in item.keywords.split(",") if k.strip()]
        output.append({
            "id": item.id,
            "article": item.article,
            "title": item.title,
            "category": item.category,
            "name": item.name,
            "keywords": keywords_list,
            "degrees": {
                "a": {"condition": item.degree_a_cond, "status": item.degree_a_status},
                "b": {"condition": item.degree_b_cond, "status": item.degree_b_status},
                "v": {"condition": item.degree_v_cond, "status": item.degree_v_status},
            }
        })
    return output


# REST API: Отримання списка унікальних категорій
@app.get("/api/categories", response_model=List[str])
def get_categories(db: Session = Depends(get_db)):
    categories = db.query(DiseaseModel.category).distinct().all()
    return [c[0] for c in categories]


# Веб-страниця (Frontend UI)
@app.get("/", response_class=HTMLResponse)
def serve_frontend():
    return """
    <!DOCTYPE html>
    <html lang="uk">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>FastAPI + SQLite • Наказ МОУ № 402</title>
        <script src="https://cdn.tailwindcss.com"></script>
        <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.4.0/css/all.min.css">
    </head>
    <body class="bg-slate-100 font-sans min-h-screen text-slate-800 p-6">
        <div class="max-w-5xl mx-auto space-y-6">

            <header class="bg-slate-900 text-white p-6 rounded-2xl shadow-md flex justify-between items-center">
                <div>
                    <h1 class="text-2xl font-bold flex items-center space-x-2">
                        <i class="fa-solid fa-database text-emerald-400"></i>
                        <span>Довідник 402 (FastAPI + SQLite)</span>
                    </h1>
                    <p class="text-xs text-slate-400 mt-1">Сервер на FastAPI працює з базою даних SQLite</p>
                </div>
                <a href="/docs" target="_blank" class="px-4 py-2 bg-emerald-600 hover:bg-emerald-500 rounded-xl text-xs font-semibold text-white transition">
                    Swagger API Docs
                </a>
            </header>

            <div class="bg-white p-6 rounded-2xl shadow-sm border border-slate-200 flex flex-col md:flex-row gap-4">
                <input type="text" id="searchInput" oninput="loadDiseases()" placeholder="Шукати в БД (наприклад: тиск, гепатит, 39)..."
                       class="flex-grow p-3.5 bg-slate-50 border border-slate-200 rounded-xl focus:outline-none focus:ring-2 focus:ring-slate-800 text-sm">

                <select id="categorySelect" onchange="loadDiseases()" class="w-full md:w-64 p-3.5 bg-slate-50 border border-slate-200 rounded-xl focus:outline-none focus:ring-2 focus:ring-slate-800 text-sm font-medium">
                    <option value="ALL">Всі категорії БД</option>
                </select>
            </div>

            <div id="resultsGrid" class="grid grid-cols-1 md:grid-cols-2 gap-4"></div>
        </div>

        <script>
            async function loadCategories() {
                const res = await fetch('/api/categories');
                const cats = await res.json();
                const select = document.getElementById('categorySelect');
                cats.forEach(c => {
                    const opt = document.createElement('option');
                    opt.value = c;
                    opt.textContent = c;
                    select.appendChild(opt);
                });
            }

            async function loadDiseases() {
                const q = document.getElementById('searchInput').value;
                const cat = document.getElementById('categorySelect').value;

                let url = `/api/diseases?q=${encodeURIComponent(q)}`;
                if (cat !== 'ALL') url += `&category=${encodeURIComponent(cat)}`;

                const res = await fetch(url);
                const data = await res.json();

                const grid = document.getElementById('resultsGrid');
                if (data.length === 0) {
                    grid.innerHTML = '<p class="col-span-2 text-center text-slate-500 py-8">Нічого не знайдено в БД.</p>';
                    return;
                }

                grid.innerHTML = data.map(item => `
                    <div class="bg-white p-5 rounded-2xl border border-slate-200 shadow-sm space-y-3">
                        <div class="flex items-center justify-between">
                            <span class="px-2.5 py-1 bg-slate-900 text-white text-xs font-bold rounded-lg">${item.title}</span>
                            <span class="text-xs text-slate-400 font-medium">${item.category}</span>
                        </div>
                        <h3 class="font-bold text-slate-900">${item.name}</h3>

                        <div class="space-y-1.5 text-xs bg-slate-50 p-3 rounded-xl border border-slate-100">
                            <div><strong class="text-red-600">Пункт «а»:</strong> ${item.degrees.a.condition}</div>
                            <div><strong class="text-amber-600">Пункт «б»:</strong> ${item.degrees.b.condition}</div>
                            <div><strong class="text-emerald-600">Пункт «в»:</strong> ${item.degrees.v.condition}</div>
                        </div>
                    </div>
                `).join('');
            }

            window.onload = () => {
                loadCategories();
                loadDiseases();
            };
        </script>
    </body>
    </html>
    """


if __name__ == "__main__":
    uvicorn.run("main:app", host="127.0.0.1", port=8000, reload=True)