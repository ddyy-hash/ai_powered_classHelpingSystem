"""Main FastAPI application - aggregates all services."""

import os
os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["OMP_NUM_THREADS"] = "1"
os.environ["MKL_NUM_THREADS"] = "1"

import asyncio
# Windows 上使用 SelectorEventLoop 避免 Proactor 问题
import sys
if sys.platform == 'win32':
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pathlib import Path
from common.core.config import settings
from common.models.response import ResponseModel
from common.security import decode_token
from services.base.auth.main import router as auth_router
from services.base.auth.main import get_user_from_db
from services.base.model_credentials.main import router as model_credentials_router
from services.base.roles.main import router as roles_router
from services.base.model_credentials.main import get_active_runtime_credentials_for_user
from services.base.model_credentials.runtime import (
    clear_request_model_credentials_context,
    set_request_model_credentials_context,
)
from services.base.registry.main import router as registry_router
from services.base.config.main import router as config_router
from services.base.flow.main import router as flow_router
from services.base.scheduler.main import router as scheduler_router
from services.base.cache.main import router as cache_router
from services.data.course.main import router as course_router, init_courses_db
from services.data.collect.main import router as collect_router
from services.data.homework.main import router as homework_router
from services.data.homework_review.main import router as homework_review_router
from services.data.portrait.main import router as portrait_router
from services.data.timeseries.main import router as timeseries_router
from services.data.feedback.main import router as feedback_router
from services.knowledge.points.main import router as knowledge_router
from services.knowledge.graph.main import router as graph_router
from services.knowledge.vector.main import router as vector_router
from services.knowledge.colbert.main import router as colbert_router
from services.knowledge.chunk.main import router as chunk_router
from services.knowledge.embedding.main import router as embedding_router
from services.knowledge.faiss_indexer.main import router as faiss_router
from services.knowledge.es_indexer.main import router as es_router
from services.knowledge.query.main import router as query_router
from services.knowledge.embedding.tfidf_main import router as tfidf_router
from services.knowledge.router.main import router as router_router
from services.knowledge.search.main import router as search_router
from services.knowledge.fusion.main import router as fusion_router
from services.knowledge.rerank.main import router as rerank_router
from services.knowledge.trimmer.main import router as trimmer_router
from services.knowledge.rag.main import router as rag_router
from services.knowledge.research.main import router as research_runtime_router
from services.knowledge.vlm.main import router as vlm_router
from services.knowledge.library.main import router as library_router
from services.knowledge.bm25_search.main import router as bm25_router
from services.knowledge.graph_search.main import router as graph_search_router
from services.intelligence.chat.main import router as chat_router
from services.intelligence.annotation.main import router as annotation_router
from services.intelligence.evaluate.main import router as evaluate_router
from services.intelligence.parse.main import router as parse_router
from services.intelligence.exercise.main import router as exercise_router
from services.intelligence.exercise.docx_exercise_generator_v2 import router as exercise_from_docx_router
from services.intelligence.exercise.incremental_drill import router as drill_router
from services.intelligence.worksheet.main import router as worksheet_router
from services.intelligence.homework_gen.main import router as homework_gen_router
from services.intelligence.homework_gen.docx_homework_generator import router as homework_gen_docx_router
from services.intelligence.warning.main import router as warning_router
from services.intelligence.code.main import router as code_router
from services.adapt.gateway.main import router as gateway_router
from services.adapt.sync.main import router as sync_router
from services.agent.template.main import router as agent_template_router
from services.agent.deploy.main import router as agent_deploy_router
from services.agent.destroy.main import router as agent_destroy_router
from services.agent.tools.main import router as agent_tools_router
from services.agent.crud.main import router as agent_crud_router
from services.visual.display.main import router as visual_router
from services.knowledge.monitoring.main import router as monitoring_router
from services.knowledge.monitoring.metrics_pusher import router as metrics_pusher_router
from services.knowledge.streaming.main import router as streaming_router
from services.knowledge.prompt.main import get_prompt_schema_sql, router as prompt_router

# P11 RAG 优化新增服务
from services.knowledge.cache.semantic_cache import router as semantic_cache_router
from services.knowledge.chunk.semantic_chunking import router as semantic_chunk_router
from services.knowledge.graphrag.main import router as graphrag_router
from services.knowledge.trr.main import router as trr_router
from services.knowledge.evaluation.ragas_evaluation import router as ragas_router

# K2-18 知识图谱服务（serve2 集成）
from services.knowledge.k2graph.main import router as k2graph_router

# Graphiti 时序知识图谱服务（getzep/graphiti）
from services.knowledge.graphiti.main import router as graphiti_router
from services.knowledge.graphiti.main import get_graphiti as _init_graphiti
# Graphiti 个性化图谱扩展（答题接入 / 学习画像叠加 / 新书导入）
from services.knowledge.graphiti.personal import router as graphiti_personal_router

# 题库管理服务（serve1 迁移）
from services.intelligence.question_bank.main import router as question_bank_router

app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="可嵌入式跨课程AI_Agent通用架构平台后端API",
    docs_url="/docs",
    redoc_url="/redoc",
)

UTF8_CONTENT_TYPES = (
    "application/json",
    "text/",
    "application/javascript",
)


def _ensure_utf8_charset(content_type: str | None) -> str | None:
    if not content_type:
        return content_type

    normalized = content_type.lower()
    if "charset=" in normalized:
        return content_type

    if any(normalized.startswith(prefix) for prefix in UTF8_CONTENT_TYPES):
        return f"{content_type}; charset=utf-8"

    return content_type

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def add_embed_headers(request, call_next):
    """Allow embedding in DingTalk/Chaoxing H5 micro-app iframes."""
    response = await call_next(request)
    # Remove restrictive framing header so H5 micro-app embedding works
    if "X-Frame-Options" in response.headers:
        del response.headers["X-Frame-Options"]
    response.headers["Content-Security-Policy"] = (
        "frame-ancestors 'self' https://*.dingtalk.com https://*.chaoxing.com https://*.utopia.gift"
    )
    return response


@app.middleware("http")
async def enforce_utf8_charset(request, call_next):
    response = await call_next(request)
    content_type = _ensure_utf8_charset(response.headers.get("content-type"))
    if content_type:
        response.headers["Content-Type"] = content_type
    return response


@app.middleware("http")
async def bind_request_model_credentials(request, call_next):
    clear_request_model_credentials_context()

    auth_header = request.headers.get("authorization", "")
    token = auth_header[7:].strip() if auth_header.lower().startswith("bearer ") else ""

    if token:
        payload = decode_token(token)
        username = payload.get("sub") if isinstance(payload, dict) else None
        if username:
            user = await get_user_from_db(username)
            if user:
                credentials = await get_active_runtime_credentials_for_user(str(user.id))
                set_request_model_credentials_context(user_id=str(user.id), credentials=credentials)

    try:
        return await call_next(request)
    finally:
        clear_request_model_credentials_context()


@app.on_event("startup")
async def startup_event():
    """Create database tables on startup."""
    from sqlalchemy import text
    from common.database.postgresql import async_engine

    try:
        from local_native import (
            collect_local_native_preflight_errors,
            is_local_native_mode,
        )

        local_native_source = {
            "LOCAL_NATIVE_RUNTIME_ROOT": settings.LOCAL_NATIVE_RUNTIME_ROOT or "",
            "HOST": settings.HOST,
            "POSTGRES_HOST": settings.POSTGRES_HOST,
            "POSTGRES_PORT": str(settings.POSTGRES_PORT),
            "NEO4J_HOST": settings.NEO4J_HOST,
            "NEO4J_PORT": str(settings.NEO4J_PORT),
            "NEO4J_USER": settings.NEO4J_USER,
            "NEO4J_PASSWORD": settings.NEO4J_PASSWORD,
            "REDIS_HOST": settings.REDIS_HOST,
            "REDIS_PORT": str(settings.REDIS_PORT),
            "MINIO_ENDPOINT": settings.MINIO_ENDPOINT,
            "ELASTICSEARCH_HOST": settings.ELASTICSEARCH_HOST,
            "ELASTICSEARCH_PORT": str(settings.ELASTICSEARCH_PORT),
            "ELASTICSEARCH_SCHEME": settings.ELASTICSEARCH_SCHEME,
            "RESEARCH_VLM_ENDPOINT": settings.RESEARCH_VLM_ENDPOINT,
        }

        if is_local_native_mode(local_native_source):
            deadline = asyncio.get_running_loop().time() + 25
            preflight_errors = collect_local_native_preflight_errors(local_native_source)
            while preflight_errors and asyncio.get_running_loop().time() < deadline:
                await asyncio.sleep(1.5)
                preflight_errors = collect_local_native_preflight_errors(local_native_source)
            if preflight_errors:
                joined = "\n- ".join(preflight_errors)
                raise RuntimeError(f"Local native preflight failed after waiting for services to become ready:\n- {joined}")
    except RuntimeError:
        raise
    except Exception as e:
        print(f"[WARN] Local native preflight skipped: {e}")
    
    # P11 新增：启动时预加载 Cross-Encoder 重排序模型
    try:
        from services.knowledge.rerank.main import preload_research_reranker_models
        if settings.RESEARCH_PRELOAD_RERANKER_BASE:
            preload_result = preload_research_reranker_models(include_heavy=settings.RESEARCH_PRELOAD_HEAVY_RERANKER)
            print(f"[OK] Reranker preload: {preload_result['loaded_models']}")
    except Exception as e:
        print(f"[WARN] Cross-Encoder model preload failed: {e}")

    try:
        from services.knowledge.embedding.main import preload_research_embedding_models
        if settings.RESEARCH_PRELOAD_EMBEDDING:
            preload_result = await preload_research_embedding_models(include_default=True, device=settings.EMBEDDING_DEVICE)
            print(f"[OK] Embedding preload: {preload_result['loaded_models']}")
    except Exception as e:
        print(f"[WARN] Embedding preload failed: {e}")

    try:
        from services.knowledge.vlm.main import preload_vlm_runtime
        if settings.RESEARCH_PRELOAD_VLM:
            preload_result = preload_vlm_runtime()
            print(f"[OK] VLM preload: {preload_result['initialized']}")
    except Exception as e:
        print(f"[WARN] VLM preload failed: {e}")

    # Graphiti 时序知识图谱预初始化（在后台异步完成，不阻塞启动）
    async def _warmup_graphiti():
        try:
            await _init_graphiti()
            from services.knowledge.graphiti.main import _graphiti_ready
            print(f"[OK] Graphiti ready: {_graphiti_ready}")
        except Exception as e:
            print(f"[WARN] Graphiti warmup failed: {e}")
    asyncio.create_task(_warmup_graphiti())

    # 个性化图谱新表自动建表
    try:
        from services.knowledge.graphiti.personal import PersonalGraphOverlay, ImportedBook
        from common.database.postgresql import async_engine, Base
        async with async_engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        print("[OK] personal_graph_overlays + imported_books tables ready")
    except Exception as e:
        print(f"[WARN] Personal graph tables creation failed: {e}")

    # 课程管理表初始化（建表 + 种子课程）
    try:
        await init_courses_db()
        print("[OK] courses table ready with seed data")
    except Exception as e:
        print(f"[WARN] courses table init failed: {e}")

    # 不再删除旧表，保留数据
    # 只有在需要重建表时才执行删除操作

    # 创建所有需要的数据库表
    tables_sql = [
        # 预警枚举类型
        """DO $$
        BEGIN
            CREATE TYPE warningtype AS ENUM ('ATTENTION_DROP', 'GRADE_FLUCTUATION', 'ENGAGEMENT_DECREASE');
        EXCEPTION
            WHEN duplicate_object THEN NULL;
        END $$;""",
        """DO $$
        BEGIN
            CREATE TYPE warninglevel AS ENUM ('HIGH', 'MEDIUM', 'LOW');
        EXCEPTION
            WHEN duplicate_object THEN NULL;
        END $$;""",
        # 用户表
        """CREATE TABLE IF NOT EXISTS users (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            username VARCHAR(50) UNIQUE NOT NULL,
            email VARCHAR(255) UNIQUE NOT NULL,
            hashed_password VARCHAR(255) NOT NULL,
            role VARCHAR(20) DEFAULT 'student',
            status VARCHAR(20) DEFAULT 'active',
            roles VARCHAR(500) DEFAULT '[]',
            permissions VARCHAR(1000) DEFAULT '[]',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )""",
        # 作业表
        """CREATE TABLE IF NOT EXISTS homework (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            homework_id VARCHAR(255) UNIQUE NOT NULL,
            student_id VARCHAR(255) NOT NULL,
            filename VARCHAR(500) NOT NULL,
            file_url TEXT NOT NULL,
            file_hash VARCHAR(64) NOT NULL,
            file_size INTEGER NOT NULL,
            mime_type VARCHAR(100) NOT NULL,
            status VARCHAR(50) DEFAULT 'pending',
            course VARCHAR(100),
            note TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )""",
        # 作业批改记录表
        """CREATE TABLE IF NOT EXISTS homework_reviews (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            review_id VARCHAR(255) UNIQUE NOT NULL,
            homework_id VARCHAR(255) NOT NULL,
            student_id VARCHAR(255) NOT NULL,
            original_filename VARCHAR(500),
            graded_filename VARCHAR(500),
            graded_file_url TEXT,
            file_size INTEGER,
            score FLOAT,
            total_score FLOAT DEFAULT 100,
            grading_status VARCHAR(50) DEFAULT 'pending',
            course VARCHAR(100),
            issue_count INTEGER DEFAULT 0,
            issues_json TEXT,
            code_issues JSONB DEFAULT '[]',
            original_content TEXT,
            grading_model VARCHAR(100) DEFAULT 'rule-based',
            grading_time TIMESTAMP,
            review_details JSONB DEFAULT '{}',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )""",
        # 画像表
        """CREATE TABLE IF NOT EXISTS portraits (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            student_id VARCHAR(255) UNIQUE NOT NULL,
            name VARCHAR(255),
            avatar_url TEXT,
            learning_style VARCHAR(50),
            intro_zh TEXT,
            intro_en TEXT,
            strengths JSONB,
            weaknesses JSONB,
            research_directions JSONB,
            education JSONB,
            work_experience JSONB,
            followers INTEGER DEFAULT 0,
            views INTEGER DEFAULT 0,
            join_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )""",
        # 评估掌握度表
        """CREATE TABLE IF NOT EXISTS mastery_records (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            student_id VARCHAR(255) NOT NULL,
            knowledge_point_id VARCHAR(255) NOT NULL,
            ability DOUBLE PRECISION DEFAULT 0.0,
            difficulty DOUBLE PRECISION DEFAULT 0.5,
            discrimination DOUBLE PRECISION DEFAULT 1.0,
            guessing DOUBLE PRECISION DEFAULT 0.25,
            mastery_level DOUBLE PRECISION DEFAULT 0.5,
            total_responses INTEGER DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )""",
        """CREATE TABLE IF NOT EXISTS mastery_record_snapshots (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            student_id VARCHAR(255) NOT NULL,
            knowledge_point_id VARCHAR(255) NOT NULL,
            source_type VARCHAR(50) NOT NULL,
            source_id VARCHAR(255),
            target_score_ratio DOUBLE PRECISION DEFAULT 0.5,
            confidence DOUBLE PRECISION DEFAULT 0.0,
            ability_before DOUBLE PRECISION DEFAULT 0.0,
            ability_after DOUBLE PRECISION DEFAULT 0.0,
            mastery_level_before DOUBLE PRECISION DEFAULT 0.0,
            mastery_level_after DOUBLE PRECISION DEFAULT 0.0,
            meta_data JSONB DEFAULT '{}'::jsonb,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )""",
        # 评估历史表
        """CREATE TABLE IF NOT EXISTS evaluation_history (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            student_id VARCHAR(255) NOT NULL,
            evaluation_type VARCHAR(100),
            score INTEGER,
            score_class VARCHAR(50),
            knowledge_points JSONB DEFAULT '[]'::jsonb,
            eval_metadata JSONB DEFAULT '{}'::jsonb,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )""",
        # 练习表
        """CREATE TABLE IF NOT EXISTS exercises (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            exercise_id VARCHAR(100) UNIQUE,
            student_id VARCHAR(100),
            question TEXT NOT NULL,
            options JSONB DEFAULT '[]'::jsonb,
            answer TEXT,
            explanation TEXT,
            knowledge_points JSONB DEFAULT '[]'::jsonb,
            exercise_type VARCHAR(50),
            difficulty VARCHAR(20),
            is_submitted INTEGER DEFAULT 0,
            submitted_answer TEXT,
            is_correct INTEGER DEFAULT 0,
            course_name VARCHAR(200) DEFAULT '',
            generated_by VARCHAR(20) DEFAULT 'llm',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            submitted_at TIMESTAMP NULL
        )""",
        # 反馈表
        """CREATE TABLE IF NOT EXISTS feedbacks (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            feedback_id VARCHAR(100) UNIQUE,
            answer_id VARCHAR(100),
            rating INTEGER,
            feedback_type VARCHAR(50),
            comment TEXT,
            correction TEXT,
            student_id VARCHAR(100),
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )""",
        # 时间序列表
        """CREATE TABLE IF NOT EXISTS timeseries_data (
            id SERIAL,
            table_name VARCHAR(100),
            time TIMESTAMPTZ NOT NULL,
            value DOUBLE PRECISION,
            tags JSONB,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )""",
        # 知识库表
        """CREATE TABLE IF NOT EXISTS knowledge_points (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            point_id VARCHAR(100) UNIQUE,
            course_id VARCHAR(100),
            name VARCHAR(255) NOT NULL,
            code VARCHAR(100) NOT NULL,
            description TEXT,
            parent_id VARCHAR(100),
            level INTEGER DEFAULT 1,
            sort_order INTEGER DEFAULT 0,
            status VARCHAR(20) DEFAULT 'active',
            meta_data JSONB,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )""",
        # 聊天会话表
        """CREATE TABLE IF NOT EXISTS chat_sessions (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            session_id VARCHAR(100) UNIQUE,
            student_id VARCHAR(100),
            course_id VARCHAR(100),
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            message_count INTEGER DEFAULT 0
        )""",
        # 聊天消息表
        """CREATE TABLE IF NOT EXISTS chat_messages (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            message_id VARCHAR(100) UNIQUE,
            session_id VARCHAR(100),
            student_id VARCHAR(100),
            role VARCHAR(20),
            content TEXT NOT NULL,
            sources JSONB,
            knowledge_point_ids JSONB,
            rating INTEGER,
            comment VARCHAR(500),
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )""",
        # 聊天反馈表
        """CREATE TABLE IF NOT EXISTS chat_feedback (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            feedback_id VARCHAR(100) UNIQUE,
            message_id VARCHAR(100),
            session_id VARCHAR(100),
            rating INTEGER,
            comment VARCHAR(500),
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )""",
        # 预警表
        """CREATE TABLE IF NOT EXISTS warnings (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            warning_id VARCHAR(100) UNIQUE,
            student_id VARCHAR(255) NOT NULL,
            student_name VARCHAR(255),
            warning_type VARCHAR(50) NOT NULL,
            level VARCHAR(20) NOT NULL,
            status VARCHAR(20) DEFAULT 'active',
            risk_score DOUBLE PRECISION DEFAULT 0.0,
            description TEXT,
            trigger_reason TEXT,
            suggestions TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )""",
        # 预警规则表
        """CREATE TABLE IF NOT EXISTS warning_rules (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            rule_name VARCHAR(255) NOT NULL,
            rule_type VARCHAR(50) NOT NULL,
            threshold DOUBLE PRECISION DEFAULT 0.3,
            enabled VARCHAR(10) DEFAULT 'true',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )""",
        # 兼容旧表结构：将 warnings / warning_rules 升级为 PostgreSQL 枚举字段
        """DO $$
        BEGIN
            IF EXISTS (
                SELECT 1 FROM information_schema.columns
                WHERE table_name = 'warnings' AND column_name = 'warning_type' AND udt_name <> 'warningtype'
            ) THEN
                ALTER TABLE warnings
                ALTER COLUMN warning_type TYPE warningtype
                USING UPPER(warning_type)::warningtype;
            END IF;
        EXCEPTION
            WHEN undefined_table THEN NULL;
        END $$;""",
        """DO $$
        BEGIN
            IF EXISTS (
                SELECT 1 FROM information_schema.columns
                WHERE table_name = 'warnings' AND column_name = 'level' AND udt_name <> 'warninglevel'
            ) THEN
                ALTER TABLE warnings
                ALTER COLUMN level TYPE warninglevel
                USING UPPER(level)::warninglevel;
            END IF;
        EXCEPTION
            WHEN undefined_table THEN NULL;
        END $$;""",
        """DO $$
        BEGIN
            IF EXISTS (
                SELECT 1 FROM information_schema.columns
                WHERE table_name = 'warning_rules' AND column_name = 'rule_type' AND udt_name <> 'warningtype'
            ) THEN
                ALTER TABLE warning_rules
                ALTER COLUMN rule_type TYPE warningtype
                USING UPPER(rule_type)::warningtype;
            END IF;
        EXCEPTION
            WHEN undefined_table THEN NULL;
        END $$;""",
        # RAG文档表
        """CREATE TABLE IF NOT EXISTS rag_documents (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            doc_id VARCHAR(100) UNIQUE NOT NULL,
            content TEXT NOT NULL,
            doc_metadata JSONB,
            course_id VARCHAR(100),
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )""",
        # RAG会话表
        """CREATE TABLE IF NOT EXISTS rag_sessions (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            session_id VARCHAR(100) UNIQUE NOT NULL,
            student_id VARCHAR(100),
            query TEXT,
            answer TEXT,
            sources JSONB,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )""",
        # 向量文档表
        """CREATE TABLE IF NOT EXISTS vector_documents (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            doc_id VARCHAR(100) UNIQUE NOT NULL,
            content TEXT NOT NULL,
            doc_metadata JSONB,
            vector_id INTEGER,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )""",
        # 练习文件表
        """CREATE TABLE IF NOT EXISTS worksheets (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            worksheet_id VARCHAR(100) UNIQUE NOT NULL,
            title VARCHAR(500) NOT NULL,
            course VARCHAR(100),
            source_doc_id VARCHAR(100),
            source_filename VARCHAR(500),
            file_url TEXT,
            file_size INTEGER DEFAULT 0,
            exercise_count INTEGER DEFAULT 0,
            exercise_type VARCHAR(100),
            difficulty VARCHAR(20),
            status VARCHAR(50) DEFAULT 'pending',
            created_by VARCHAR(100),
            exercises_content JSONB DEFAULT '[]'::jsonb,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )""",
        *get_prompt_schema_sql(),
        # PDF 作业模板表
        """CREATE TABLE IF NOT EXISTS pdf_homework_templates (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            template_id VARCHAR(100) UNIQUE,
            name VARCHAR(200),
            file_name VARCHAR(500),
            file_url TEXT,
            file_key VARCHAR(500),
            file_size INTEGER DEFAULT 0,
            template_structure JSONB DEFAULT '{}'::jsonb,
            content_summary TEXT,
            status VARCHAR(50) DEFAULT 'pending',
            parse_error TEXT,
            created_by VARCHAR(100),
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )""",
        # 为已存在的 exercises 表追加新列（幂等，列已存在时忽略错误）
        "ALTER TABLE exercises ADD COLUMN IF NOT EXISTS course_name VARCHAR(200) DEFAULT ''",
        "ALTER TABLE exercises ADD COLUMN IF NOT EXISTS generated_by VARCHAR(20) DEFAULT 'llm'",
        # 将旧库 answer/submitted_answer 从 VARCHAR(50) 升级为 TEXT（编程题答案超长保护）
        "ALTER TABLE exercises ALTER COLUMN answer TYPE TEXT USING answer::TEXT",
        "ALTER TABLE exercises ALTER COLUMN submitted_answer TYPE TEXT USING submitted_answer::TEXT",
        # 题库表（serve1 迁移）
        """CREATE TABLE IF NOT EXISTS question_bank (
            id VARCHAR(36) PRIMARY KEY,
            question_text TEXT NOT NULL,
            question_type VARCHAR(20) NOT NULL DEFAULT 'choice',
            difficulty VARCHAR(20) NOT NULL DEFAULT 'medium',
            knowledge_points JSONB,
            options JSONB,
            answer TEXT NOT NULL DEFAULT '',
            explanation TEXT DEFAULT '',
            source VARCHAR(50) DEFAULT 'pdf_import',
            source_file VARCHAR(500),
            is_ai_generated BOOLEAN NOT NULL DEFAULT false,
            rotation_group INTEGER,
            last_used_date TIMESTAMP,
            usage_count INTEGER NOT NULL DEFAULT 0,
            quality_score FLOAT,
            created_at TIMESTAMP NOT NULL DEFAULT now(),
            updated_at TIMESTAMP NOT NULL DEFAULT now()
        )""",
        "CREATE INDEX IF NOT EXISTS idx_question_type ON question_bank (question_type)",
        "CREATE INDEX IF NOT EXISTS idx_difficulty ON question_bank (difficulty)",
        "CREATE INDEX IF NOT EXISTS idx_rotation_group ON question_bank (rotation_group)",
        "CREATE INDEX IF NOT EXISTS idx_knowledge_points ON question_bank USING gin (knowledge_points)",
        "CREATE INDEX IF NOT EXISTS idx_last_used_date ON question_bank (last_used_date)",
    ]
    
    async with async_engine.begin() as conn:
        for sql in tables_sql:
            try:
                await conn.execute(text(sql))
            except Exception as e:
                print(f"Table init warning: {e}")
    
    print("All database tables created!")
    
    # Seed demo user
    from services.base.auth.main import seed_demo_user
    try:
        await seed_demo_user()
        print("Demo user seeded!")
    except Exception as e:
        print(f"Seed user warning: {e}")

    # Initialize default Prompt templates
    from services.knowledge.prompt.main import init_default_prompts
    try:
        await init_default_prompts()
        print("Default Prompt templates initialized!")
    except Exception as e:
        print(f"Init prompts warning: {e}")

    # 预加载重排序模型 (P11 优化：移除动态加载，确保重排序始终可用)
    from services.knowledge.rerank.main import initialize_reranker
    try:
        reranker_ready = initialize_reranker(model_name="bge-reranker-base")
        if reranker_ready:
            print("Cross-Encoder Reranker 模型预加载成功!")
        else:
            print("Cross-Encoder Reranker 模型未加载完整，当前使用降级策略")
    except Exception as e:
        print(f"预加载重排序模型失败：{e}，将在首次请求时加载")

    # 初始化语义缓存 (P11 优化：基于向量相似度的缓存复用)
    from services.knowledge.cache.semantic_cache import initialize_cache, SemanticCacheConfig
    try:
        cache_config = SemanticCacheConfig(
            max_size=1000,
            default_ttl=3600,
            similarity_threshold=0.85
        )
        await initialize_cache(cache_config)
        print("语义缓存初始化成功!")
    except Exception as e:
        print(f"语义缓存初始化失败：{e}")

    # 初始化 GraphRAG 引擎 (P11 优化：图结构增强向量检索)
    from services.knowledge.graphrag.main import build_graphrag_from_neo4j
    # 注意：GraphRAG 引擎在首次请求时懒加载，避免启动时 Neo4j 未就绪


@app.get("/", response_model=ResponseModel)
async def root():
    """Root endpoint."""
    return ResponseModel(
        code=200,
        message="欢迎使用AI-Agent教育平台API",
        data={
            "name": settings.APP_NAME,
            "version": settings.APP_VERSION,
            "docs": "/docs"
        }
    )


@app.get("/health", response_model=ResponseModel)
async def health_check():
    """Health check endpoint."""
    return ResponseModel(
        code=200,
        message="服务健康",
        data={"status": "healthy"}
    )


# Register routers
app.include_router(auth_router, prefix=settings.API_PREFIX)
app.include_router(model_credentials_router, prefix=settings.API_PREFIX)
app.include_router(roles_router, prefix=settings.API_PREFIX)
app.include_router(registry_router, prefix=settings.API_PREFIX)
app.include_router(config_router, prefix=settings.API_PREFIX)
app.include_router(flow_router, prefix=settings.API_PREFIX)
app.include_router(scheduler_router, prefix=settings.API_PREFIX)
app.include_router(cache_router, prefix=settings.API_PREFIX)
app.include_router(course_router,  prefix=settings.API_PREFIX)   # 全局课程管理
app.include_router(collect_router, prefix=settings.API_PREFIX)
app.include_router(homework_router, prefix=settings.API_PREFIX)
app.include_router(homework_review_router, prefix=settings.API_PREFIX)
app.include_router(portrait_router, prefix=settings.API_PREFIX)
app.include_router(timeseries_router, prefix=settings.API_PREFIX)
app.include_router(feedback_router, prefix=settings.API_PREFIX)
app.include_router(knowledge_router, prefix=settings.API_PREFIX)
app.include_router(graph_router, prefix=settings.API_PREFIX)
app.include_router(vector_router, prefix=settings.API_PREFIX)
app.include_router(colbert_router, prefix=settings.API_PREFIX)
app.include_router(chunk_router, prefix=settings.API_PREFIX)
app.include_router(embedding_router, prefix=settings.API_PREFIX)
app.include_router(faiss_router, prefix=settings.API_PREFIX)
app.include_router(es_router, prefix=settings.API_PREFIX)
app.include_router(query_router, prefix=settings.API_PREFIX)
app.include_router(tfidf_router, prefix=settings.API_PREFIX)
app.include_router(router_router, prefix=settings.API_PREFIX)
app.include_router(search_router, prefix=settings.API_PREFIX)
app.include_router(fusion_router, prefix=settings.API_PREFIX)
app.include_router(rerank_router, prefix=settings.API_PREFIX)
app.include_router(trimmer_router, prefix=settings.API_PREFIX)
app.include_router(rag_router, prefix=settings.API_PREFIX)
app.include_router(research_runtime_router, prefix=settings.API_PREFIX)
app.include_router(vlm_router, prefix=settings.API_PREFIX)
app.include_router(library_router, prefix=settings.API_PREFIX)
app.include_router(bm25_router, prefix=settings.API_PREFIX)
app.include_router(graph_search_router, prefix=settings.API_PREFIX)
app.include_router(chat_router, prefix=settings.API_PREFIX)
app.include_router(annotation_router, prefix=settings.API_PREFIX)
app.include_router(evaluate_router, prefix=settings.API_PREFIX)
app.include_router(parse_router, prefix=settings.API_PREFIX)
app.include_router(exercise_router,           prefix=settings.API_PREFIX)
app.include_router(exercise_from_docx_router, prefix=settings.API_PREFIX)   # serve1: DOCX批注→练习生成(v2)
app.include_router(drill_router,              prefix=settings.API_PREFIX)   # 增量式个性化训练
app.include_router(worksheet_router,          prefix=settings.API_PREFIX)
app.include_router(homework_gen_router,       prefix=settings.API_PREFIX)
app.include_router(homework_gen_docx_router,  prefix=settings.API_PREFIX)   # serve1: DOCX批注→作业PDF
app.include_router(warning_router, prefix=settings.API_PREFIX)
app.include_router(code_router, prefix=settings.API_PREFIX)
app.include_router(gateway_router, prefix=settings.API_PREFIX)
app.include_router(sync_router, prefix=settings.API_PREFIX)
app.include_router(agent_template_router, prefix=settings.API_PREFIX)
app.include_router(agent_deploy_router, prefix=settings.API_PREFIX)
app.include_router(agent_destroy_router, prefix=settings.API_PREFIX)
app.include_router(agent_tools_router, prefix=settings.API_PREFIX)
app.include_router(agent_crud_router, prefix=settings.API_PREFIX)
app.include_router(visual_router, prefix=settings.API_PREFIX)
app.include_router(monitoring_router, prefix=settings.API_PREFIX)
app.include_router(metrics_pusher_router, prefix=settings.API_PREFIX)
app.include_router(streaming_router, prefix=settings.API_PREFIX)
app.include_router(prompt_router, prefix=settings.API_PREFIX)

# P11 RAG 优化新增路由
app.include_router(semantic_cache_router, prefix=settings.API_PREFIX)
app.include_router(semantic_chunk_router, prefix=settings.API_PREFIX)
app.include_router(graphrag_router, prefix=settings.API_PREFIX)
app.include_router(trr_router, prefix=settings.API_PREFIX)
app.include_router(ragas_router, prefix=settings.API_PREFIX)

# K2-18 知识图谱路由（serve2 集成）
app.include_router(k2graph_router, prefix=settings.API_PREFIX)

# Graphiti 时序知识图谱路由（getzep/graphiti + Neo4j）
app.include_router(graphiti_router, prefix=settings.API_PREFIX)
# Graphiti 个性化图谱路由（答题接入 / 学习画像叠加 / 新书导入）
app.include_router(graphiti_personal_router, prefix=settings.API_PREFIX)

# 题库管理路由（serve1 迁移）
app.include_router(question_bank_router, prefix=settings.API_PREFIX)

# 挂载前端 dist 静态文件（挂载到 /app 路径，避开 /api/v1/*）
_frontend_dist = Path(__file__).resolve().parents[1] / "class_system" / "frontend" / "dist"
if _frontend_dist.exists():
    app.mount("/app", StaticFiles(directory=str(_frontend_dist), html=True), name="frontend")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main:app",
        host=settings.HOST,
        port=settings.PORT,
        reload=settings.DEBUG
    )
