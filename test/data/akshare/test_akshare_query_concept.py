import unittest

from sync.query import AkshareQuery

import akshare as ak


class ApplicationRunner(unittest.TestCase):

    def setUp(self):
        self.querier = AkshareQuery()
        print("setUp")


    def tearDown(self):
        self.querier.close()

    def test_query_concepts(self):
        stock_codes = [
            "871396",
            "873576",
            "301137",
            "300963",
            "301082",
            "833781",
            "600558"
        ]

        # 所有股票的概念板块的交集
        joint_concepts = set()
        for code in stock_codes:
            query = {
                "代码": code
            }

            df = self.querier.query(collection="industry_concept_cons", query=query)
            assert len(df) > 0
            concepts = df["concept"].values
            if len(joint_concepts) == 0:
                joint_concepts = set(concepts)
            else:
                # print(f'代码[${code}]所属的概念板块: {concepts}, joint_concepts: {joint_concepts}')
                joint_concepts = joint_concepts & set(concepts)
                # print(f'代码[${code}]所属的概念板块: {concepts}, joint_concepts: {joint_concepts}')
                print()
                if len(joint_concepts) == 0:
                    print('不可能有交集了')
                    break

            # print(f'代码[${code}]所属的概念板块: {df["concept"].values}')

        print(f'所有股票的概念板块的交集: {joint_concepts}')
        # query = {
        #     "代码": {"$in": stock_codes}
        # }
        #
        # df = self.querier.query(collection="industry_concept_cons", query=query)
        # assert len(df) > 0

    def test_query_basic(self):
        stock_comment_detail_scrd_focus_em_df = ak.stock_comment_detail_scrd_focus_em(symbol="002261")
        print(stock_comment_detail_scrd_focus_em_df)