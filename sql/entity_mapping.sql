/*
 Navicat Premium Data Transfer

 Source Server         : localhost
 Source Server Type    : MySQL
 Source Server Version : 80405
 Source Host           : localhost:3306
 Source Schema         : mall

 Target Server Type    : MySQL
 Target Server Version : 80405
 File Encoding         : 65001
*/

SET NAMES utf8mb4;
SET FOREIGN_KEY_CHECKS = 0;

-- ----------------------------
-- Table structure for entity_mapping
-- ----------------------------
DROP TABLE IF EXISTS `entity_mapping`;
CREATE TABLE `entity_mapping`  (
  `id` int NOT NULL AUTO_INCREMENT COMMENT '主键',
  `entity_type` varchar(255) CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci NULL DEFAULT NULL COMMENT '实体类型（spu_name,attr_name,attr_value）',
  `std_name` varchar(255) CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci NULL DEFAULT NULL COMMENT '标准词',
  `synonym` varchar(255) CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci NULL DEFAULT NULL COMMENT '同义词',
  `distance` double NULL DEFAULT NULL COMMENT '距离',
  `is_reviewed` int NULL DEFAULT NULL COMMENT '是否通过审核（1：审核通过，0：审核未通过）',
  PRIMARY KEY (`id`) USING BTREE,
  UNIQUE INDEX `unique_idx`(`std_name` ASC, `synonym` ASC) USING BTREE
) ENGINE = InnoDB CHARACTER SET = utf8mb4 COLLATE = utf8mb4_general_ci ROW_FORMAT = Dynamic;

SET FOREIGN_KEY_CHECKS = 1;
