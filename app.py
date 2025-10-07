#!/usr/bin/env python3
"""
Madec System Backend - VERSÃO GRATUITA
Ultra-otimizado para Railway
"""

from flask import Flask, jsonify, request
from flask_cors import CORS
from flask_jwt_extended import JWTManager, create_access_token, jwt_required, get_jwt_identity
from werkzeug.security import generate_password_hash, check_password_hash
import sqlite3
import os
from datetime import datetime, timedelta
import logging
from threading import Lock

# Configuração mínima de logging
logging.basicConfig(level=logging.WARNING)
logger = logging.getLogger(__name__)

# Gerenciador de banco otimizado
class DatabaseManager:
    def __init__(self):
        self.lock = Lock()
        self.connection = None
        self.db_path = 'madec.db'
    
    def get_connection(self):
        with self.lock:
            if not self.connection:
                self.connection = sqlite3.connect(self.db_path, check_same_thread=False)
                self.connection.row_factory = sqlite3.Row
            return self.connection

db_manager = DatabaseManager()

def create_app():
    app = Flask(__name__)
    
    # Configurações
    app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'madec-secret-2024')
    app.config['JWT_SECRET_KEY'] = os.environ.get('JWT_SECRET_KEY', 'jwt-secret-2024')
    app.config['JWT_ACCESS_TOKEN_EXPIRES'] = timedelta(hours=12)
    
    # CORS
    CORS(app, origins="*")
    
    # JWT
    jwt = JWTManager(app)
    
    # Inicializar banco
    init_database()
    
    @app.route('/api/ping', methods=['GET'])
    def ping():
        return jsonify({'status': 'awake', 'message': 'Madec System ativo'})
    
    @app.route('/api/health', methods=['GET'])
    def health():
        try:
            conn = db_manager.get_connection()
            result = conn.execute('SELECT COUNT(*) as count FROM usuarios').fetchone()
            return jsonify({
                'success': True,
                'message': 'Sistema funcionando',
                'users': result['count']
            })
        except Exception as e:
            return jsonify({'success': False, 'message': str(e)}), 500
    
    @app.route('/api/auth/login', methods=['POST'])
    def login():
        try:
            data = request.get_json()
            email = data.get('email', '').strip().lower()
            senha = data.get('senha', '')
            
            if not email or not senha:
                return jsonify({'success': False, 'message': 'Email e senha obrigatórios'}), 400
            
            conn = db_manager.get_connection()
            user = conn.execute('SELECT * FROM usuarios WHERE email = ?', (email,)).fetchone()
            
            if user and check_password_hash(user['senha'], senha):
                token = create_access_token(identity=str(user['id']))
                return jsonify({
                    'success': True,
                    'message': 'Login realizado',
                    'data': {
                        'access_token': token,
                        'usuario': {'id': user['id'], 'nome': user['nome'], 'email': user['email']}
                    }
                })
            else:
                return jsonify({'success': False, 'message': 'Credenciais inválidas'}), 401
        except Exception as e:
            return jsonify({'success': False, 'message': 'Erro no login'}), 500
    
    @app.route('/api/projetos', methods=['GET'])
    @jwt_required()
    def get_projetos():
        try:
            conn = db_manager.get_connection()
            projetos = conn.execute('SELECT * FROM projetos WHERE ativo = 1 ORDER BY id DESC LIMIT 20').fetchall()
            
            projetos_list = []
            for p in projetos:
                projetos_list.append({
                    'id': p['id'], 'nome': p['nome'], 'descricao': p['descricao'],
                    'status': p['status'], 'orcamento': float(p['orcamento'] or 0)
                })
            
            return jsonify({'success': True, 'data': projetos_list})
        except Exception as e:
            return jsonify({'success': False, 'message': 'Erro ao buscar projetos'}), 500
    
    @app.route('/api/projetos', methods=['POST'])
    @jwt_required()
    def create_projeto():
        try:
            data = request.get_json()
            nome = data.get('nome', '').strip()
            
            if not nome:
                return jsonify({'success': False, 'message': 'Nome obrigatório'}), 400
            
            conn = db_manager.get_connection()
            cursor = conn.execute('''
                INSERT INTO projetos (nome, descricao, status, orcamento, ativo)
                VALUES (?, ?, ?, ?, 1)
            ''', (nome, data.get('descricao', ''), data.get('status', 'Planejamento'), float(data.get('orcamento', 0))))
            
            conn.commit()
            return jsonify({'success': True, 'message': 'Projeto criado', 'data': {'id': cursor.lastrowid}})
        except Exception as e:
            return jsonify({'success': False, 'message': 'Erro ao criar projeto'}), 500
    
    @app.route('/api/projetos/<int:projeto_id>', methods=['DELETE'])
    @jwt_required()
    def delete_projeto(projeto_id):
        try:
            conn = db_manager.get_connection()
            conn.execute('UPDATE projetos SET ativo = 0 WHERE id = ?', (projeto_id,))
            conn.commit()
            return jsonify({'success': True, 'message': 'Projeto excluído'})
        except Exception as e:
            return jsonify({'success': False, 'message': 'Erro ao excluir'}), 500
    
    return app

def init_database():
    conn = db_manager.get_connection()
    
    conn.execute('''CREATE TABLE IF NOT EXISTS usuarios (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        nome TEXT NOT NULL,
        email TEXT UNIQUE NOT NULL,
        senha TEXT NOT NULL,
        ativo INTEGER DEFAULT 1
    )''')
    
    conn.execute('''CREATE TABLE IF NOT EXISTS projetos (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        nome TEXT NOT NULL,
        descricao TEXT,
        status TEXT DEFAULT 'Planejamento',
        orcamento DECIMAL(10,2) DEFAULT 0,
        ativo INTEGER DEFAULT 1
    )''')
    
    # Criar admin se não existir
    admin = conn.execute('SELECT id FROM usuarios WHERE email = ?', ('admin@madec.com',)).fetchone()
    if not admin:
        senha_hash = generate_password_hash('123456')
        conn.execute('INSERT INTO usuarios (nome, email, senha) VALUES (?, ?, ?)',
                    ('Admin Madec', 'admin@madec.com', senha_hash))
    
    conn.commit()

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    app = create_app()
    app.run(host='0.0.0.0', port=port, debug=False)

