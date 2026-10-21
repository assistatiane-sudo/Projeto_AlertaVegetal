CREATE DATABASE projeto_AlertaVegetal;

USE projeto_AlertaVegetal;

CREATE TABLE vegetais (
    id_vegetal INT PRIMARY KEY 
AUTO_INCREMENT,
    nome VARCHAR(50) NOT NULL,
    data_compra DATE,
    data_validade DATE,
    quantidade INT,
    estado VARCHAR(30)
);


CREATE TABLE desperdicios (
    id_desperdicio INT PRIMARY 
KEY AUTO_INCREMENT,
    id_vegetal INT,
    motivo VARCHAR(100),
    quantidade_perdida INT,
    data_perda DATE,
    FOREIGN KEY (id_vegetal)
REFERENCES vegetais (id_vegetal)
);


INSERT INTO vegetais(nome, data_compra, data_validade, quantidade, estado)
VALUES
( "Alface","2026-09-20","2026-09-24",5,"Estragado" ) ,
( "Tomate","2026-09-21","2026-09-28",10, "Bom" ) ,
( "Banana","2026-09-22","2026-09-25",8,"Estragado" ) ,
( "Cenoura","2026-09-20","2026-09-30",12,"Bom" );

INSERT INTO desperdicios(id_vegetal, motivo, quantidade_perdida, data_perda)
VALUES
(1,"passou da validade","3","2026-09-25") ,
(3,"Amadurecimento excessivo","4","2026-09-26");


SELECT * FROM vegetais;
SELECT * FROM vegetais WHERE estado = "Estragado" ;
SELECT * FROM desperdicios;

SELECT * FROM vegetais;
SELECT 
	desperdicios.id_desperdicio,
    vegetais.nome as Vegetal,
    desperdicios.motivo,
    desperdicios.quantidade_perdida,
    desperdicios.data_perda
FROM desperdicios
INNER JOIN vegetais ON desperdicios.id_vegetal = vegetais.id_vegetal;


CREATE TABLE usuario(
  id_usuario INT PRIMARY KEY 
  AUTO_INCREMENT,
  nome VARCHAR(100) NOT NULL,
  email VARCHAR(100) NOT NULL,
  senha VARCHAR(50) NOT NULL
  );
  
  CREATE TABLE  fornecedor (
  id_fornecedor INT PRIMARY KEY 
  AUTO_INCREMENT,
  nome VARCHAR(100) NOT NULL,
  telefone VARCHAR(20),
  email VARCHAR(100),
  endereco VARCHAR(150)
  );
  
  CREATE TABLE cliente (
  id_cliente INT PRIMARY KEY 
  AUTO_INCREMENT,
  nome VARCHAR(100) NOT NULL,
  telefone VARCHAR(20),
  email VARCHAR(100),
  endereco VARCHAR(150)
  );
  
  INSERT INTO usuario(nome, email, senha) VALUES
  (" Tatiane Assis", "TAssis@gmail.com", "1254"),
  ("Beatriz Assis", "BeAssis@gmail.com", "5467");
  
  INSERT INTO fornecedor(nome, telefone, email, endereco) VALUES
  ("Horta Verde", "449897889", "hortaverde@gmail.com","Rua das Flores, 100"),
  ("Fazenda Boa Colheita", "4456678979", "boacolheita@gmail.com", "Estrada Rural, 50");
  
  INSERT INTO cliente(nome, telefone, email, endereco) VALUES
  ("Maria Oliveira","4459978677","maria@gmailcom","Rua Paraná, 200"),
  ("Joao Santos","4459967898","joao@gmail.com","Rua Brasil,300");
  
  
CREATE USER 'Alerta_user' @'localhost'IDENTIFIED BY '123456';
GRANT ALL PRIVILEGES
ON projeto_AlertaVegetal.*
TO 'Alerta_user'@'localhost';

flush PRIVILEGES;