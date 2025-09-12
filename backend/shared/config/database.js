const { Pool } = require('pg');

// Database configuration
const config = {
  development: {
    username: process.env.DB_USERNAME || 'ecolearn_user',
    password: process.env.DB_PASSWORD || 'ecolearn_pass',
    database: process.env.DB_NAME || 'ecolearn_db',
    host: process.env.DB_HOST || 'localhost',
    port: process.env.DB_PORT || 5432,
    dialect: 'postgres',
    logging: process.env.NODE_ENV === 'development' ? console.log : false,
    pool: {
      max: 10,
      min: 0,
      acquire: 30000,
      idle: 10000
    },
    define: {
      underscored: true,
      freezeTableName: true,
      charset: 'utf8',
      dialectOptions: {
        collate: 'utf8_general_ci'
      }
    }
  },
  
  test: {
    username: process.env.DB_USERNAME || 'ecolearn_user',
    password: process.env.DB_PASSWORD || 'ecolearn_pass',
    database: process.env.DB_NAME || 'ecolearn_test',
    host: process.env.DB_HOST || 'localhost',
    port: process.env.DB_PORT || 5432,
    dialect: 'postgres',
    logging: false,
    pool: {
      max: 5,
      min: 0,
      acquire: 30000,
      idle: 10000
    }
  },
  
  production: {
    username: process.env.DB_USERNAME,
    password: process.env.DB_PASSWORD,
    database: process.env.DB_NAME,
    host: process.env.DB_HOST,
    port: process.env.DB_PORT || 5432,
    dialect: 'postgres',
    logging: false,
    pool: {
      max: 20,
      min: 5,
      acquire: 60000,
      idle: 10000
    },
    dialectOptions: {
      ssl: process.env.DB_SSL === 'true' ? {
        require: true,
        rejectUnauthorized: false
      } : false
    }
  }
};

const environment = process.env.NODE_ENV || 'development';
const dbConfig = config[environment];

// Create connection pool for raw queries
const createPool = () => {
  return new Pool({
    user: dbConfig.username,
    host: dbConfig.host,
    database: dbConfig.database,
    password: dbConfig.password,
    port: dbConfig.port,
    max: dbConfig.pool.max,
    idleTimeoutMillis: dbConfig.pool.idle,
    connectionTimeoutMillis: dbConfig.pool.acquire,
    ssl: dbConfig.dialectOptions?.ssl || false
  });
};

// Database utilities
const DatabaseUtils = {
  // Execute raw SQL query
  async executeQuery(query, params = []) {
    const pool = createPool();
    try {
      const result = await pool.query(query, params);
      return result.rows;
    } catch (error) {
      console.error('Database query error:', error);
      throw error;
    } finally {
      await pool.end();
    }
  },

  // Check database connection
  async testConnection() {
    const pool = createPool();
    try {
      await pool.query('SELECT NOW()');
      console.log('✅ Database connection test successful');
      return true;
    } catch (error) {
      console.error('❌ Database connection test failed:', error.message);
      return false;
    } finally {
      await pool.end();
    }
  },

  // Get database statistics
  async getDatabaseStats() {
    const queries = {
      tableStats: `
        SELECT 
          schemaname,
          tablename,
          attname,
          n_distinct,
          correlation
        FROM pg_stats 
        WHERE schemaname = 'public'
        ORDER BY tablename, attname;
      `,
      
      tableSizes: `
        SELECT 
          tablename,
          pg_size_pretty(pg_total_relation_size(schemaname||'.'||tablename)) as size
        FROM pg_tables 
        WHERE schemaname = 'public'
        ORDER BY pg_total_relation_size(schemaname||'.'||tablename) DESC;
      `,
      
      indexUsage: `
        SELECT 
          indexrelname,
          idx_tup_read,
          idx_tup_fetch
        FROM pg_stat_user_indexes
        ORDER BY idx_tup_read DESC;
      `
    };

    const pool = createPool();
    try {
      const [tableStats, tableSizes, indexUsage] = await Promise.all([
        pool.query(queries.tableStats),
        pool.query(queries.tableSizes),
        pool.query(queries.indexUsage)
      ]);

      return {
        tableStats: tableStats.rows,
        tableSizes: tableSizes.rows,
        indexUsage: indexUsage.rows
      };
    } catch (error) {
      console.error('Error getting database stats:', error);
      throw error;
    } finally {
      await pool.end();
    }
  },

  // Optimize database performance
  async optimizeDatabase() {
    const optimizationQueries = [
      'VACUUM ANALYZE;',
      'REINDEX DATABASE ' + dbConfig.database + ';'
    ];

    const pool = createPool();
    try {
      for (const query of optimizationQueries) {
        await pool.query(query);
      }
      console.log('✅ Database optimization completed');
      return true;
    } catch (error) {
      console.error('❌ Database optimization failed:', error);
      return false;
    } finally {
      await pool.end();
    }
  }
};

// InfluxDB configuration for time-series data
const InfluxDBConfig = {
  url: process.env.INFLUXDB_URL || 'http://localhost:8086',
  token: process.env.INFLUXDB_TOKEN,
  org: process.env.INFLUXDB_ORG || 'ecolearn',
  bucket: process.env.INFLUXDB_BUCKET || 'environmental_data',
  
  // Measurement schemas
  measurements: {
    environmental_monitoring: {
      tags: ['sensor_id', 'location', 'sensor_type'],
      fields: ['air_quality', 'water_quality', 'noise_level', 'temperature', 'humidity']
    },
    
    student_engagement: {
      tags: ['student_id', 'session_id', 'content_id'],
      fields: ['attention_level', 'interaction_count', 'completion_percentage', 'time_spent']
    },
    
    system_metrics: {
      tags: ['service_name', 'instance_id'],
      fields: ['cpu_usage', 'memory_usage', 'response_time', 'error_rate']
    }
  }
};

// Redis configuration for caching
const RedisConfig = {
  host: process.env.REDIS_HOST || 'localhost',
  port: process.env.REDIS_PORT || 6379,
  password: process.env.REDIS_PASSWORD,
  db: process.env.REDIS_DB || 0,
  
  // Cache TTL settings (in seconds)
  ttl: {
    user_session: 3600, // 1 hour
    content_cache: 1800, // 30 minutes
    leaderboard: 300, // 5 minutes
    ai_model_cache: 7200, // 2 hours
    iot_data: 60 // 1 minute
  },
  
  // Key prefixes
  prefixes: {
    session: 'session:',
    user: 'user:',
    content: 'content:',
    leaderboard: 'leaderboard:',
    ai_cache: 'ai:',
    iot: 'iot:'
  }
};

// MongoDB configuration for content storage
const MongoDBConfig = {
  uri: process.env.MONGODB_URI || 'mongodb://localhost:27017/ecolearn_content',
  options: {
    useNewUrlParser: true,
    useUnifiedTopology: true,
    maxPoolSize: 10,
    serverSelectionTimeoutMS: 5000,
    socketTimeoutMS: 45000,
  },
  
  // Collections
  collections: {
    generated_content: 'generated_content',
    multimedia_assets: 'multimedia_assets',
    ai_model_cache: 'ai_model_cache',
    user_interactions: 'user_interactions'
  }
};

module.exports = {
  ...dbConfig,
  DatabaseUtils,
  InfluxDBConfig,
  RedisConfig,
  MongoDBConfig,
  createPool
};