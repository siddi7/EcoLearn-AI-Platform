const { Op } = require('sequelize');

class BaseRepository {
  constructor(model) {
    this.model = model;
  }

  // Basic CRUD operations
  async create(data, options = {}) {
    try {
      return await this.model.create(data, options);
    } catch (error) {
      this.handleError('create', error);
    }
  }

  async findById(id, options = {}) {
    try {
      return await this.model.findByPk(id, options);
    } catch (error) {
      this.handleError('findById', error);
    }
  }

  async findOne(where, options = {}) {
    try {
      return await this.model.findOne({ where, ...options });
    } catch (error) {
      this.handleError('findOne', error);
    }
  }

  async findAll(options = {}) {
    try {
      return await this.model.findAll(options);
    } catch (error) {
      this.handleError('findAll', error);
    }
  }

  async findAndCountAll(options = {}) {
    try {
      return await this.model.findAndCountAll(options);
    } catch (error) {
      this.handleError('findAndCountAll', error);
    }
  }

  async update(id, data, options = {}) {
    try {
      const [updatedRowsCount] = await this.model.update(data, {
        where: { id },
        ...options
      });
      
      if (updatedRowsCount === 0) {
        throw new Error(`No record found with id: ${id}`);
      }
      
      return await this.findById(id, options);
    } catch (error) {
      this.handleError('update', error);
    }
  }

  async delete(id, options = {}) {
    try {
      const deletedRowsCount = await this.model.destroy({
        where: { id },
        ...options
      });
      
      if (deletedRowsCount === 0) {
        throw new Error(`No record found with id: ${id}`);
      }
      
      return { deleted: true, id };
    } catch (error) {
      this.handleError('delete', error);
    }
  }

  async bulkCreate(data, options = {}) {
    try {
      return await this.model.bulkCreate(data, options);
    } catch (error) {
      this.handleError('bulkCreate', error);
    }
  }

  async bulkUpdate(data, where, options = {}) {
    try {
      return await this.model.update(data, { where, ...options });
    } catch (error) {
      this.handleError('bulkUpdate', error);
    }
  }

  async bulkDelete(where, options = {}) {
    try {
      return await this.model.destroy({ where, ...options });
    } catch (error) {
      this.handleError('bulkDelete', error);
    }
  }

  // Advanced query methods
  async findWithPagination(options = {}) {
    const {
      page = 1,
      limit = 10,
      orderBy = 'createdAt',
      orderDirection = 'DESC',
      where = {},
      include = [],
      attributes
    } = options;

    const offset = (page - 1) * limit;

    try {
      const result = await this.model.findAndCountAll({
        where,
        include,
        attributes,
        limit: parseInt(limit),
        offset: parseInt(offset),
        order: [[orderBy, orderDirection]],
        distinct: true
      });

      return {
        data: result.rows,
        pagination: {
          currentPage: parseInt(page),
          totalPages: Math.ceil(result.count / limit),
          totalItems: result.count,
          itemsPerPage: parseInt(limit),
          hasNextPage: page < Math.ceil(result.count / limit),
          hasPreviousPage: page > 1
        }
      };
    } catch (error) {
      this.handleError('findWithPagination', error);
    }
  }

  async search(searchTerm, searchFields = [], options = {}) {
    const whereConditions = searchFields.map(field => ({
      [field]: {
        [Op.iLike]: `%${searchTerm}%`
      }
    }));

    try {
      return await this.findAll({
        where: {
          [Op.or]: whereConditions
        },
        ...options
      });
    } catch (error) {
      this.handleError('search', error);
    }
  }

  async findByDateRange(dateField, startDate, endDate, options = {}) {
    try {
      return await this.findAll({
        where: {
          [dateField]: {
            [Op.between]: [startDate, endDate]
          }
        },
        ...options
      });
    } catch (error) {
      this.handleError('findByDateRange', error);
    }
  }

  async count(where = {}) {
    try {
      return await this.model.count({ where });
    } catch (error) {
      this.handleError('count', error);
    }
  }

  async exists(where) {
    try {
      const count = await this.count(where);
      return count > 0;
    } catch (error) {
      this.handleError('exists', error);
    }
  }

  // Aggregation methods
  async sum(field, where = {}) {
    try {
      return await this.model.sum(field, { where });
    } catch (error) {
      this.handleError('sum', error);
    }
  }

  async avg(field, where = {}) {
    try {
      return await this.model.avg(field, { where });
    } catch (error) {
      this.handleError('avg', error);
    }
  }

  async min(field, where = {}) {
    try {
      return await this.model.min(field, { where });
    } catch (error) {
      this.handleError('min', error);
    }
  }

  async max(field, where = {}) {
    try {
      return await this.model.max(field, { where });
    } catch (error) {
      this.handleError('max', error);
    }
  }

  // Transaction support
  async executeInTransaction(callback, transaction = null) {
    const { sequelize } = this.model;
    
    if (transaction) {
      return await callback(transaction);
    }

    return await sequelize.transaction(async (t) => {
      return await callback(t);
    });
  }

  // Batch operations
  async batchProcess(items, batchSize = 100, processor) {
    const results = [];
    
    for (let i = 0; i < items.length; i += batchSize) {
      const batch = items.slice(i, i + batchSize);
      const batchResults = await Promise.all(
        batch.map(item => processor(item))
      );
      results.push(...batchResults);
    }
    
    return results;
  }

  // Soft delete support
  async softDelete(id, options = {}) {
    try {
      return await this.update(id, { 
        deletedAt: new Date(),
        isActive: false 
      }, options);
    } catch (error) {
      this.handleError('softDelete', error);
    }
  }

  async restore(id, options = {}) {
    try {
      return await this.update(id, { 
        deletedAt: null,
        isActive: true 
      }, options);
    } catch (error) {
      this.handleError('restore', error);
    }
  }

  // Validation helpers
  validateRequiredFields(data, requiredFields) {
    const missingFields = requiredFields.filter(field => !data[field]);
    
    if (missingFields.length > 0) {
      throw new Error(`Missing required fields: ${missingFields.join(', ')}`);
    }
  }

  validateDataTypes(data, fieldTypes) {
    for (const [field, expectedType] of Object.entries(fieldTypes)) {
      if (data[field] !== undefined && typeof data[field] !== expectedType) {
        throw new Error(`Field '${field}' must be of type ${expectedType}`);
      }
    }
  }

  // Error handling
  handleError(operation, error) {
    console.error(`Repository ${operation} error:`, {
      model: this.model.name,
      operation,
      error: error.message,
      stack: error.stack
    });

    // Transform Sequelize errors to more user-friendly messages
    if (error.name === 'SequelizeValidationError') {
      const validationErrors = error.errors.map(err => ({
        field: err.path,
        message: err.message,
        value: err.value
      }));
      
      throw new Error(`Validation failed: ${JSON.stringify(validationErrors)}`);
    }

    if (error.name === 'SequelizeUniqueConstraintError') {
      const field = error.errors[0]?.path || 'field';
      throw new Error(`${field} must be unique`);
    }

    if (error.name === 'SequelizeForeignKeyConstraintError') {
      throw new Error('Referenced record does not exist');
    }

    throw error;
  }

  // Utility methods
  async getTableInfo() {
    try {
      return await this.model.describe();
    } catch (error) {
      this.handleError('getTableInfo', error);
    }
  }

  async truncate(options = {}) {
    try {
      return await this.model.truncate(options);
    } catch (error) {
      this.handleError('truncate', error);
    }
  }
}

module.exports = BaseRepository;